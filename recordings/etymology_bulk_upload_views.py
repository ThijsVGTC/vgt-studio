import logging
import re
from pathlib import PurePosixPath
from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.files import File
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .etymology_recording_upload_forms import (
    EtymologyRecordingUploadForm,
)
from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    EtymologyVideoAttempt,
    SignbankEntry,
)
from .permissions import can_edit_signbank
from .services.signbank_etymology_pairs import get_etymology_pairs
from .services.video_processing import prepare_signbank_video


logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(
    r"(?P<gloss>.+)-ety-(?P<pair_number>[0-9]+)\.mp4",
    re.IGNORECASE,
)


class BulkUploadConflict(ValueError):
    pass


def upload_error(message, status=400, *, unknown=False):
    return JsonResponse(
        {
            "success": False,
            "outcomeUnknown": unknown,
            "error": message,
        },
        status=status,
    )


@login_required
@require_GET
def etymology_bulk_upload_page(request):
    return render(
        request,
        "recordings/etymology_bulk_upload.html",
    )


@login_required
@require_GET
def etymology_bulk_upload_config(request):
    return JsonResponse({
        "canUpload": can_edit_signbank(request.user),
        "csrfToken": get_token(request),
        "maxUploadBytes": 250 * 1024 * 1024,
        "urls": {
            # verwijderd stukje + waarom: dezelfde upload verwerkt etymologie en voorbeeldzinnen.
            #             "submit": reverse("etymology_bulk_upload_file"),
            "submit": reverse("paired_bulk_file"),
            "examples": reverse("examples_record"),
            "recordings": reverse("recording_list"),
            "recordingList": reverse("etymology_recording_list"),
        },
    })


@login_required
@require_POST
@csrf_protect
def etymology_bulk_upload_file(request):
    if not can_edit_signbank(request.user):
        return upload_error(
            # verwijderd stukje + waarom: gedeelde toegangscontrole.
            #             "Je mag geen etymologievideo’s uploaden.",
            "Je mag geen video’s uploaden.",
            403,
        )

    uploaded = request.FILES.get("video")

    if uploaded is None:
        return upload_error("Kies een videobestand.")

    filename = PurePosixPath(
        uploaded.name.replace("\\", "/")
    ).name.strip()

    example = re.fullmatch(r"(.+)-vbz-(nieuw)?([0-9]{1,10})\.mp4", filename, re.IGNORECASE)
    if example:
        return upload_example(request, filename, example)
    match = FILENAME_PATTERN.fullmatch(filename)

    if not match:
        # verwijderd stukje + waarom: ook gewone gebaren via de gedeelde upload verwerken.
        #         return upload_error(
        #             # verwijderd stukje + waarom: beide typen accepteren.
        #             #             "Gebruik GLOSS-ety-PAARNUMMER.mp4, "
        #             #             "bijvoorbeeld AA-GENT-A-ety-2.mp4."
        #             "Gebruik de bestandsnaam van het opnamescherm met -ety- of -vbz-."
        #         )
        if re.search(r"-(?:ety|vbz)-", filename, re.I):
            return upload_error("Controleer het paarnummer in de bestandsnaam.")
        # verwijderd stukje + waarom: registreer ook bij gebaren wie de video indient.
        #         return upload_gloss(uploaded, filename)
        return upload_gloss(uploaded, filename, request.user.get_username())

    gloss = match.group("gloss").strip()
    raw_pair_number = match.group("pair_number")

    if (
        not gloss
        or len(gloss) > 255
        or len(raw_pair_number) > 10
    ):
        return upload_error("De bestandsnaam is ongeldig.")

    pair_number = int(raw_pair_number)

    if pair_number > 2147483647:
        return upload_error("Het paarnummer is ongeldig.")

    entries = list(
        SignbankEntry.objects.filter(
            gloss__iexact=gloss,
        )[:2]
    )

    if len(entries) != 1:
        return upload_error(
            "De gloss is niet gevonden of komt meerdere keren voor. "
            "Het bestand is niet gekoppeld.",
            409,
        )

    entry = entries[0]

    candidates = list(
        EtymologyRecording.objects
        .select_related("workflow")
        .filter(
            workflow__signbank_entry=entry,
            workflow__pair_number=pair_number,
            status=EtymologyRecording.Status.CAPTURED,
        )[:2]
    )

    if len(candidates) != 1:
        return upload_error(
            "Er moet precies één opname voor dit paar "
            "op bulk-upload wachten. Controleer de opnamelijst.",
            409,
        )

    item = candidates[0]

    if not item.capture_approved_at or not item.capture_pair_revision:
        return upload_error(
            "De handmatige opnamegoedkeuring ontbreekt. "
            "Controleer de opnameopdracht.",
            409,
        )

    form = EtymologyRecordingUploadForm(
        {
            "source_type": "upload",
            "expected_revision": item.capture_pair_revision,
            "expected_updated_at": item.updated_at.isoformat(),
        },
        {"video": uploaded},
    )

    if not form.is_valid():
        return upload_error(
            " ".join(
                str(message)
                for messages in form.errors.values()
                for message in messages
            )
        )

    stored_name = None
    committed = False
    storage = EtymologyVideoAttempt._meta.get_field("video").storage

    try:
        pair = next(
            (
                pair
                for pair in get_etymology_pairs(entry.signbank_id)
                if pair["pairNumber"] == pair_number
            ),
            None,
        )

        if pair is None or pair["ambiguous"]:
            raise BulkUploadConflict(
                "Het etymologiepaar ontbreekt of de koppeling "
                "moet worden nagekeken."
            )

        if pair["revision"] != item.capture_pair_revision:
            raise BulkUploadConflict(
                "Het etymologiepaar is sinds de opname gewijzigd. "
                "Controleer het paar voordat je de video koppelt."
            )

        with prepare_signbank_video(uploaded) as prepared:
            with transaction.atomic():
                current = (
                    EtymologyRecording.objects
                    .select_for_update()
                    .select_related("workflow__signbank_entry")
                    .get(pk=item.pk)
                )

                if (
                    current.status != "CAPTURED"
                    or current.updated_at != item.updated_at
                    or current.workflow_id != item.workflow_id
                    or current.capture_pair_revision
                        != item.capture_pair_revision
                    or current.workflow.pair_number != pair_number
                    or current.workflow.signbank_entry.signbank_id
                        != entry.signbank_id
                    or current.workflow.signbank_entry.gloss.casefold()
                        != gloss.casefold()
                ):
                    raise BulkUploadConflict(
                        "De opname is inmiddels gewijzigd. "
                        "Controleer de opnamelijst."
                    )

                if EtymologyVideoAttempt.objects.filter(
                    recording=current,
                    review_status__in=[
                        "PENDING", "PROCESSING", "CHECK_REQUIRED",
                    ],
                ).exists():
                    raise BulkUploadConflict(
                        "Er staat al een video voor deze opname "
                        "op controle. Het bestand is niet vervangen."
                    )

                now = timezone.now()

                claimed = EtymologyRecording.objects.filter(
                    pk=current.pk,
                    status="CAPTURED",
                    updated_at=item.updated_at,
                ).update(
                    status=EtymologyRecording.Status.REVIEW,
                    updated_at=now,
                )

                if not claimed:
                    raise BulkUploadConflict(
                        "Deze opname is ondertussen verwerkt. "
                        "Controleer de opnamelijst."
                    )

                attempt = EtymologyVideoAttempt(
                    recording=current,
                    source_type=EtymologyVideoAttempt.SourceType.UPLOAD,
                    target_signbank_id=entry.signbank_id,
                    target_pair_number=pair_number,
                    expected_pair_revision=item.capture_pair_revision,
                    uploaded_by=request.user,
                )

                with prepared.open("rb") as source:
                    attempt.video.save(
                        f"{uuid4().hex}.mp4",
                        File(source),
                        save=False,
                    )

                stored_name = attempt.video.name
                attempt.save()

                EtymologyPairWorkflow.objects.filter(
                    pk=current.workflow_id,
                ).update(
                    status=EtymologyPairWorkflow.Status.QUEUED,
                    updated_at=now,
                )

            committed = True

    except BulkUploadConflict as exc:
        return upload_error(str(exc), 409)

    except ValueError as exc:
        return upload_error(str(exc))

    except IntegrityError:
        return upload_error(
            "De video kon niet worden gekoppeld. "
            "Controleer of er al een video op controle staat.",
            409,
        )

    except Exception:
        logger.exception(
            "Bulk-upload etymologievideo niet bevestigd: %s",
            filename,
        )
        return upload_error(
            "Geen opslagbevestiging ontvangen. Controleer "
            "de opnamelijst voordat je dit bestand opnieuw uploadt.",
            500,
            unknown=True,
        )

    finally:
        if stored_name and not committed:
            try:
                referenced = EtymologyVideoAttempt.objects.filter(
                    video=stored_name,
                ).exists()

                if not referenced:
                    storage.delete(stored_name)

            except Exception:
                logger.exception(
                    "Opruimen niet-gekoppelde upload mislukt: %s",
                    stored_name,
                )

    return JsonResponse({
        "success": True,
        "filename": filename,
        "recordingId": item.pk,
        "gloss": entry.gloss,
        "pairNumber": pair_number,
        "message": "Video gekoppeld en klaargezet voor videocontrole.",
    })


def upload_example(request, filename, match):
    from .paired_recordings import source
    from .paired_views import workflow, State
    gloss, new, number = match.groups()
    key = int(number)
    if key > 2147483647:
        return upload_error("Ongeldig nummer.")
    entries = list(SignbankEntry.objects.filter(gloss__iexact=gloss.strip()).only("signbank_id")[:2])
    if len(entries) != 1:
        return upload_error("De gloss ontbreekt of is niet uniek.", 409)
    candidates = workflow.jobs.filter(signbank_id=entries[0].signbank_id, state=State.CAPTURED,
                                      captured_at__isnull=False)
    candidates = candidates.filter(pk=key, pair_number=None) if new else candidates.filter(pair_number=key)
    jobs = list(candidates[:2])
    if len(jobs) != 1:
        return upload_error("Er moet precies één goedgekeurde voorbeeldzinopname op upload wachten.", 409)
    job = jobs[0]
    try:
        _, conflict = source(job, {})
        if conflict:
            return upload_error(conflict, 409)
        if not workflow.submit(request, job, bulk=True):
            return upload_error("Deze opname is ondertussen gewijzigd.", 409)
    except ValueError as exc:
        return upload_error(str(exc))
    except Exception:
        logger.exception("Voorbeeldzinupload niet bevestigd voor %s", job.pk)
        return upload_error("Controleer de opnamelijst voor je opnieuw uploadt.", 500, unknown=True)
    return JsonResponse(dict(success=True, filename=filename, recordingId=job.pk, gloss=job.gloss,
                             pairNumber=job.pair_number, message="Voorbeeldzin staat klaar voor videocontrole."))


# verwijderd stukje + waarom: indiener doorgeven aan de gedeelde controle.
# def upload_gloss(uploaded, filename):
def upload_gloss(uploaded, filename, username):
    """Gewoon gebaar uit de opnamelijst koppelen zonder een eerdere video te vervangen."""
    from .models import RecordingItem
    from .thumbnail_utils import generate_thumbnail_for_item

    stem = PurePosixPath(filename).stem.strip()
    if not stem or not filename.lower().endswith(".mp4") or not 0 < uploaded.size <= 250 * 1024 * 1024:
        return upload_error("Kies een niet-leeg MP4-bestand van maximaal 250 MB.")
    gloss, _, suffix = stem.rpartition("-")
    item = None
    if suffix.isascii() and suffix.isdigit():
        number = int(suffix)
        if number <= 2147483647:
            item = RecordingItem.objects.filter(signbank_id=number).first()
        if item and stem != suffix and gloss.strip().casefold() != item.gloss_id.strip().casefold():
            return upload_error("De gloss hoort niet bij dit Signbank-ID.", 409)
        if not item and stem == suffix:
            return upload_error("Dit Signbank-ID staat niet in de opnamelijst.", 409)
    if not item:
        matches = list(RecordingItem.objects.filter(gloss_id__iexact=stem)[:2])
        if len(matches) != 1:
            return upload_error("Geen unieke opname gevonden. Controleer de gloss of gebruik het Signbank-ID.", 409)
        item = matches[0]
    if item.new_video:
        return upload_error("Er is al een video gekoppeld. Het bestand is niet vervangen.", 409)

    # De verwerking gebeurt buiten de transactie. Controleer het doel opnieuw na conversie.
    stored = None
    try:
        with prepare_signbank_video(uploaded) as converted, converted.open("rb") as stream:
            with transaction.atomic():
                fresh = RecordingItem.objects.select_for_update().filter(
                    pk=item.pk, signbank_id=item.signbank_id, gloss_id=item.gloss_id).first()
                if not fresh or fresh.new_video:
                    return upload_error("De opname is ondertussen gewijzigd.", 409)
                fresh.new_video.save(f"{fresh.signbank_id}-{uuid4().hex}.mp4", File(stream), save=False)
                stored = fresh.new_video
                fresh.new_video_status = "WACHT_OP_CONTROLE"
                fresh.review_status = "OPGENOMEN"
                fresh.recording_workflow_status = "TODO"
                fresh.signbank_exported = False
                fresh.video_review_remarks = ""
                fresh.video_uploaded_by = username
                fresh.video_uploaded_at = timezone.now()
                # verwijderd stukje + waarom: indiengegevens samen met de video opslaan.
                #                 fresh.save(update_fields=["new_video", "new_video_status", "review_status",
                fresh.save(update_fields=["video_uploaded_by", "video_uploaded_at",
                    "new_video", "new_video_status", "review_status",
                    "recording_workflow_status", "signbank_exported", "video_review_remarks"])
            stored = None
    except Exception as exc:
        if stored:
            stored.storage.delete(stored.name)
        if isinstance(exc, ValueError):
            return upload_error(str(exc))
        logger.exception("Upload gebaar %s niet bevestigd", item.pk)
        return upload_error("Controleer de opnamelijst voor je opnieuw uploadt.", 500, unknown=True)
    try:
        generate_thumbnail_for_item(fresh, source_path=fresh.new_video.path, force=True)
    except Exception:
        logger.exception("Miniatuur voor gebaar %s niet aangemaakt", item.pk)
    return JsonResponse(dict(success=True, filename=filename, recordingId=item.pk, gloss=item.gloss_id,
        message=f"{item.gloss_id} ({item.signbank_id}) staat klaar voor videocontrole."))
