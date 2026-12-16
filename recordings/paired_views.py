"""Eén werkvoorraad voor planning, camera, upload en controle van video-tekstparen."""
import logging
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.management import call_command
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.db import transaction
from .models import PairedAttempt
from django.db.models import Q
from django.http import FileResponse, JsonResponse, Http404
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .example_sentence_forms import ExampleSentencePairForm
from .models import PairedRecording, SignbankEntry
from .permissions import can_edit_signbank
from .services.paired_content_pairs import get_pairs, save_pair
from .services.paired_content_types import EXAMPLE_SENTENCE
from .services.video_processing import prepare_signbank_video
from .signbank_deletion import get_signbank_identity

logger = logging.getLogger(__name__)
State = PairedRecording.State


def error(message, status=400):
    # verwijderd stukje + waarom: het gedeelde beoordelingsscherm verwacht ook bij fouten een expliciete status.
    #     return JsonResponse({"error": message}, status=status)
    return JsonResponse({"ok": False, "error": message}, status=status)


class PairedWorkflow:
    # Een volgend type registreert hier zijn eigen formulier en rollen.
    def __init__(self, content, form):
        self.content = content
        self.form = form

    @property
    def jobs(self):
        return PairedRecording.objects.filter(kind=self.content.key)

    @property
    def directory(self):
        # Buiten /media/ bewaren, want die map is zonder login bereikbaar.
        return Path(settings.BASE_DIR) / "data" / "paired" / self.content.key

    def change(self, job, **fields):
        # Ook onder SQLite mag slechts één tabblad dezelfde versie wijzigen.
        fields.update(version=job.version + 1, updated_at=timezone.now())
        return self.jobs.filter(pk=job.pk, version=job.version, state=job.state).update(**fields)

    @transaction.atomic
    def plan(self, request):
        data = request.POST
        entry = get_object_or_404(SignbankEntry, signbank_id=int(data["signbank_id"]))
        text = data.get("text", "").strip()
        if self.content.text_required and not text:
            return error("Vul de Nederlandse vertaling in.")
        number = None
        revision = ""
        published = False
        if data.get("pair_number"):
            number = int(data["pair_number"])
            pair = next((p for p in get_pairs(self.content, entry.signbank_id)
                         if p["pairNumber"] == number), None)
            if not pair or pair["ambiguous"] or pair["revision"] != data.get("revision"):
                return error("Dit paar is gewijzigd of dubbel. Herlaad de gegevens.", 409)
            existing = self.jobs.select_for_update().filter(
                signbank_id=entry.signbank_id, pair_number=number,
            ).exclude(state=State.APPROVED).first()
            if existing:
                if existing.removed_from_list:
                    existing.removed_from_list = False
                    existing.save(update_fields=["removed_from_list"])
                    return JsonResponse({"id": existing.pk})
                return error("Dit paar staat al in de opnamelijst.", 409)
            revision = pair["revision"]
            published = pair["published"]
        job = self.jobs.create(kind=self.content.key, signbank_id=entry.signbank_id,
                               gloss=entry.gloss, text=text, created_by=request.user.pk,
                               published=published,
                               pair_number=number, revision=revision)
        return JsonResponse({"id": job.pk})

    # verwijderd stukje + waarom: bewaar per poging het bestand en de beoordeling, ook na heropname.
    #     def submit(self, request, job):
    #         if job.state not in (State.PLANNED, State.REJECTED):
    #             return False
    #         form = self.form(request.POST, request.FILES)
    #         if not form.is_valid():
    #             raise ValueError(" ".join(msg for errors in form.errors.values() for msg in errors))
    #         if form.cleaned_data["source_type"] not in ("upload", "webcam"):
    #             raise ValueError("Kies een opname of upload.")
    #         self.directory.mkdir(parents=True, exist_ok=True)
    #         target = self.directory / (uuid4().hex + ".mp4")
    #         with prepare_signbank_video(form.cleaned_data["video"]) as prepared:
    #             with target.open("xb") as stream, Path(prepared).open("rb") as source:
    #                 import shutil
    #                 shutil.copyfileobj(source, stream)
    #         if self.change(job, state=State.REVIEW, video=target.name, text=form.cleaned_data["text"]):
    #             if job.video:
    #                 (self.directory / job.video).unlink(missing_ok=True)
    #             return True
    #         target.unlink(missing_ok=True)
    #         return False
    def submit(self, request, job, *, bulk=False, fields=None):
        allowed = (State.CAPTURED,) if bulk else (State.PLANNED, State.REJECTED)
        if job.state not in allowed or (bulk and not job.captured_at):
            return False
        if fields is None:
            fields = {"source_type": "upload", "text": job.text} if bulk else request.POST
        form = self.form(fields, request.FILES)
        if not form.is_valid():
            raise ValueError(" ".join(msg for errors in form.errors.values() for msg in errors))
        if form.cleaned_data["source_type"] not in ("upload", "webcam"):
            raise ValueError("Kies een opname of upload.")
        self.directory.mkdir(parents=True, exist_ok=True)
        target = self.directory / (uuid4().hex + ".mp4")
        committed = False
        try:
            import shutil
            with prepare_signbank_video(form.cleaned_data["video"]) as prepared:
                with target.open("xb") as stream, Path(prepared).open("rb") as source:
                    shutil.copyfileobj(source, stream)
            with transaction.atomic():
                text = form.cleaned_data["text"]
                if not self.change(job, state=State.REVIEW, video=target.name, text=text):
                    return False
                PairedAttempt.objects.create(job=job, video=target.name, text=text,
                                             uploaded_by=request.user.get_username())
            committed = True
            return True
        finally:
            if not committed:
                target.unlink(missing_ok=True)

    def finish_review(self, job, request, state, **fields):
        with transaction.atomic():
            if not self.change(job, state=state, reviewed_by=request.user.pk, **fields):
                return False
            job.attempts.filter(status="PENDING").update(
                status="APPROVED" if state == State.APPROVED else "REJECTED",
                remarks=request.POST.get("remarks", "").strip(), reviewed_at=timezone.now(),
                reviewed_by=request.user.get_username())
        return True


    def approve(self, request, job):
        identity = get_signbank_identity(request.user)
        if not identity:
            return error("Koppel eerst een actieve Signbank-gebruiker.", 403)
        if job.state != State.REVIEW or not self.change(job, state=State.SAVING):
            return error("Deze opname is al in behandeling.", 409)
        # Twee databases. Bij een onbekende uitkomst nooit automatisch opnieuw invoegen.
        # verwijderd stukje + waarom: de zojuist gereserveerde status en versie zijn al bekend.
        #         job.refresh_from_db()
        job.state = State.SAVING
        job.version += 1
        # Bij een ontbrekend veld behouden we ook zonder React de bestaande status.
        published = request.POST.get("published", "1" if job.published else "0") == "1"
        try:
            pair = save_pair(self.content, job.signbank_id, job.text, identity.signbank_id,
                             pair_number=job.pair_number, expected_revision=job.revision,
                             prepared_video_path=self.directory / job.video,
                             # verwijderd stukje + waarom: bij een heropname mag een ontbrekend veld de publicatie niet opheffen.
                             #                              published=request.POST.get("published") == "1")
                             published=published)
        except ValueError:
            self.change(job, state=State.REVIEW)
            raise
        warning = ""
        if job.pair_number is None:
            from .services.example_notifications import notify_new
            warning = notify_new(job.signbank_id, job.gloss, pair["pairNumber"])
        # verwijderd stukje + waarom: werk de poging en de opdracht samen bij.
        #         self.change(job, state=State.APPROVED, pair_number=pair["pairNumber"],
        #                     published=published, reviewed_by=request.user.pk, video="")
        self.finish_review(job, request, State.APPROVED, pair_number=pair["pairNumber"],
                           published=published, video="")
        try:
            # verwijderd stukje + waarom: ook goedgekeurde video’s terug kunnen bekijken.
            #             (self.directory / job.video).unlink(missing_ok=True)
            #             call_command
            # Het bestand blijft beschikbaar in de beveiligde beoordelingshistoriek.
            call_command("sync_signbank", signbank_id=job.signbank_id, verbosity=0)
        except Exception:
            logger.exception("Paar opgeslagen. Controleer tijdelijke video en Studio-sync.")
            # verwijderd stukje + waarom: bevestig de beoordeling bij een synchronisatiefout.
            #             return JsonResponse({"warning": "Opgeslagen. Controleer de Studio-sync en tijdelijke video."})
            return JsonResponse({"ok": True, "warning": "Opgeslagen. Controleer de Studio-sync."})
        # verwijderd stukje + waarom: ook een melding over de mailaflevering teruggeven.
        #         return JsonResponse({"ok": True})
        #
        #
        # workflow
        return JsonResponse({"ok": True, "warning": warning})


workflow = PairedWorkflow(EXAMPLE_SENTENCE, ExampleSentencePairForm)


@login_required
@require_GET
def page(request, section):
    return render(request, "recordings/paired.html", {"section": section})


@login_required
@require_GET
def listing(request):
    params = request.GET
    mode = params.get("section")
    query = params.get("q", "").strip()
    if mode == "list":
        # verwijderd stukje + waarom: ook het vorige endpoint toont uitsluitend aanwezige paren.
        #         # verwijderd stukje + waarom: de lijst heeft geen uitgebreide Signbank-velden nodig.
        #         #         rows = SignbankEntry.objects.order_by("gloss", "signbank_id")
        #         rows = SignbankEntry.objects.only("gloss", "signbank_id").order_by("gloss", "signbank_id")
        from .etymology_list_views import etymology_list
        return etymology_list(request, examples=True)
    else:
        if not can_edit_signbank(request.user):
            return error("Geen toegang tot opnames.", 403)
        rows = workflow.jobs.order_by("-updated_at", "-pk")
        if mode == "review":
            rows = rows.filter(state__in=[State.REVIEW, State.SAVING])
        elif mode == "record":
            rows = rows.filter(state__in=[State.PLANNED, State.REJECTED])
        else:
            rows = rows.filter(state=State.APPROVED)
    if query:
        match = Q(gloss__icontains=query)
        if query.isdecimal() and len(query) <= 10:
            match |= Q(signbank_id=int(query))
        if mode != "list":
            match |= Q(text__icontains=query)
        rows = rows.filter(match)
    page_data = Paginator(rows, 25).get_page(params.get("page"))
    items = []
    for row in page_data:
        item = dict(gloss=row.gloss, signbank_id=row.signbank_id)
        if mode != "list":
            item.update(published=row.published,
                        id=row.pk, version=row.version, text=row.text, remarks=row.remarks,
                        state=row.state, label=row.get_state_display(), pair_number=row.pair_number,
                        video=reverse("paired_video", args=[row.pk]) if row.video else "")
        items.append(item)
    return JsonResponse(dict(items=items, pages=page_data.paginator.num_pages,
                             csrf=get_token(request), edit=can_edit_signbank(request.user)))


@login_required
@require_GET
def details(request, signbank_id):
    try:
        # verwijderd stukje + waarom: één antwoord voor de bestaande URL en de React-werkruimte.
        #         return JsonResponse({"pairs": get_pairs(workflow.content, signbank_id)})
        from .example_editor import attach_previews
        pairs = get_pairs(workflow.content, signbank_id)
        for pair in pairs:
            attach_previews(pair)
        get_object_or_404(SignbankEntry.objects.only("pk"), signbank_id=signbank_id)
        return JsonResponse({
            "deleteUrl": reverse("examples_delete", args=[signbank_id]),
            "saveUrl": reverse("examples_save", args=[signbank_id]), "signbankId": signbank_id,
            # verwijderd stukje + waarom: ook lokaal opgeslagen videos afspelen.
            #             "success": True, "pairs": get_pairs(workflow.content, signbank_id),
            "success": True, "pairs": pairs,
            "canEdit": can_edit_signbank(request.user), "csrfToken": get_token(request),
            "planUrl": reverse("paired_action"), "maxUploadBytes": 250 * 1024 * 1024,
        })
    except ValueError as exc:
        return error(str(exc))


@login_required
@require_GET
def video(request, pk):
    if not can_edit_signbank(request.user):
        raise Http404
    job = get_object_or_404(workflow.jobs.exclude(video=""), pk=pk)
    response = FileResponse((workflow.directory / job.video).open("rb"), content_type="video/mp4")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def action(request, signbank_id=None):
    if not can_edit_signbank(request.user):
        return error("Geen bewerkrechten.", 403)
    if signbank_id is not None:
        return error("Gebruik de opnameplanning en videocontrole.", 409)
    data = request.POST
    try:
        if data.get("action") == "plan":
            return workflow.plan(request)
        job = get_object_or_404(workflow.jobs, pk=int(data["id"]))
        if job.version != int(data["version"]):
            return error("De opname is gewijzigd. Vernieuw de lijst.", 409)
        if data["action"] == "submit" and workflow.submit(request, job):
            return JsonResponse({"ok": True})
        if data["action"] == "approve":
            return workflow.approve(request, job)
        if data["action"] == "reject" and job.state == State.REVIEW:
            note = data.get("remarks", "").strip()
            if not 1 <= len(note) <= 5000:
                return error("Geef een reden van maximaal 5000 tekens.")
            # verwijderd stukje + waarom: bewaar de reden en zet de opdracht terug in de opnamelijst.
            #             if workflow.change(job, state=State.REJECTED, remarks=note, reviewed_by=request.user.pk):
            if workflow.finish_review(job, request, State.REJECTED, remarks=note, captured_at=None):
                return JsonResponse({"ok": True})
        return error("Actie niet meer mogelijk. Vernieuw de lijst.", 409)
    except Http404:
        raise
    except (KeyError, OverflowError):
        return error("Ongeldige aanvraag.")
    except (ValueError, ValidationError) as exc:
        return error(str(exc))
    except Exception:
        logger.exception("Fout bij verwerking van een opname")
        return error("Uitkomst onzeker. Vernieuw de lijst en controleer Signbank.", 500)
