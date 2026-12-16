"""Rechtstreeks bewerken in Signbank en geselecteerde paren opnieuw inplannen."""
import json
import logging
from contextlib import nullcontext
from urllib.parse import unquote
from django.contrib.auth.decorators import login_required
from django.core.management import call_command
from django.db import transaction
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .models import SignbankEntry
from .paired_views import workflow, error, State
from .permissions import can_edit_signbank
from .services.example_notifications import notify_new
from .services.paired_content_pairs import get_pairs, save_pair
from .services.paired_video_storage import PairedVideoStorage
from .services.video_processing import prepare_signbank_video
from .signbank_deletion import get_signbank_identity

logger = logging.getLogger(__name__)


def local_file(url):
    storage = PairedVideoStorage(workflow.content)
    if not url.startswith(storage.base_url):
        return None
    path = (storage.root / unquote(url[len(storage.base_url):])).resolve()
    if path.is_relative_to(storage.root) and path.suffix == ".mp4" and path.is_file():
        return path
    return None


def attach_previews(row):
    for video in row["videos"]:
        if local_file(video["text"]):
            video["preview"] = reverse("examples_preview", args=[
                row.get("signbank_id", row.get("signbankId")), video["id"]])


@login_required
@require_GET
def preview(request, signbank_id, note_id):
    for pair in get_pairs(workflow.content, signbank_id):
        for video in pair["videos"]:
            if video["id"] == note_id:
                path = local_file(video["text"])
                if path:
                    return FileResponse(path.open("rb"), content_type="video/mp4")
    raise Http404


@login_required
@require_POST
def save(request, signbank_id):
    if not can_edit_signbank(request.user):
        return error("Geen bewerkrechten.", 403)
    identity = get_signbank_identity(request.user)
    if not identity:
        return error("Koppel een actieve Signbank-gebruiker.", 403)
    entry = get_object_or_404(SignbankEntry, signbank_id=signbank_id)
    form = workflow.form(request.POST, request.FILES)
    if not form.is_valid():
        return error(" ".join(msg for errors in form.errors.values() for msg in errors))
    data = form.cleaned_data
    number = data["pair_number"]
    if number is not None and workflow.jobs.filter(signbank_id=signbank_id, pair_number=number).exclude(
            state=State.APPROVED).exists():
        return error("Dit paar staat al in de opnamelijst. Rond die opname eerst af.", 409)
    keep = data["source_type"] == "keep"
    try:
        with nullcontext() if keep else prepare_signbank_video(data["video"]) as path:
            pair = save_pair(workflow.content, signbank_id, data["text"], identity.signbank_id,
                             pair_number=number, expected_revision=data["expected_revision"],
                             prepared_video_path=path, keep_video=keep, published=data["published"])
    except ValueError as exc:
        return error(str(exc))
    warnings = []
    if number is None:
        warnings.append(notify_new(signbank_id, entry.gloss, pair["pairNumber"]))
    try:
        call_command("sync_signbank", signbank_id=signbank_id, verbosity=0)
    except Exception:
        logger.exception("Voorbeeldzin opgeslagen, synchronisatie mislukt.")
        warnings.append("Controleer de Studio-synchronisatie.")
    return JsonResponse({"success": True, "warning": " ".join(filter(None, warnings))})


@login_required
@require_POST
def bulk(request):
    if not can_edit_signbank(request.user):
        return error("Geen bewerkrechten.", 403)
    try:
        items = json.loads(request.POST["pairs"])
        if not isinstance(items, list) or not 1 <= len(items) <= 500:
            raise ValueError
        keys = {(int(item["signbank_id"]), int(item["pair_number"])) for item in items}
    except (KeyError, TypeError, ValueError, OverflowError):
        return error("Selecteer 1 tot 500 geldige paren.")
    entries = SignbankEntry.objects.in_bulk({pk for pk, _ in keys}, field_name="signbank_id")
    count = 0
    with transaction.atomic():
        for pk, entry in entries.items():
            for pair in get_pairs(workflow.content, pk):
                number = pair["pairNumber"]
                if (pk, number) not in keys or pair["ambiguous"]:
                    continue
                existing = workflow.jobs.select_for_update().filter(
                    signbank_id=pk, pair_number=number,
                ).exclude(state=State.APPROVED).first()
                if existing:
                    if existing.removed_from_list:
                        existing.removed_from_list = False
                        existing.save(update_fields=["removed_from_list"])
                        count += 1
                    continue
                workflow.jobs.create(kind=workflow.content.key, signbank_id=pk, pair_number=number,
                                     gloss=entry.gloss, created_by=request.user.pk, revision=pair["revision"],
                                     published=pair["published"], text=pair["texts"][0]["text"] if pair["texts"] else "")
                count += 1
    return JsonResponse({"success": True, "message": f"{count} van {len(keys)} toegevoegd aan opnames."})
