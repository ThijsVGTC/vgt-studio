import logging

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .models import EtymologyRecording
from .permissions import can_edit_signbank
from .recording_notes import related_recording_notes
from .services.signbank_etymology_pairs import get_etymology_pairs
from .services.etymology_series import get_etymology_series_context



logger = logging.getLogger(__name__)


@login_required
@require_GET
def etymology_recording_screen(request, recording_id):
    get_object_or_404(EtymologyRecording, pk=recording_id)
    return render(
        request,
        "recordings/etymology_recording_screen.html",
        {"recording_id": recording_id},
    )


@login_required
@require_GET
def etymology_recording_screen_data(request, recording_id):
    item = get_object_or_404(
        EtymologyRecording.objects.select_related("workflow__signbank_entry"),
        pk=recording_id,
    )
    workflow = item.workflow
    entry = workflow.signbank_entry

    try:
        pair = next(
            (
                pair for pair in get_etymology_pairs(entry.signbank_id)
                if pair["pairNumber"] == workflow.pair_number
            ),
            None,
        )
    except Exception:
        logger.exception("Etymologiepaar ophalen mislukt voor opname %s", item.pk)
        return JsonResponse(
            {"error": "Signbank kon niet worden gelezen. Probeer opnieuw."},
            status=503,
        )

    attempts = list(item.video_attempts.select_related("uploaded_by", "reviewed_by"))
    awaiting_review = any(
        attempt.review_status in {"PENDING", "PROCESSING", "CHECK_REQUIRED"}
        for attempt in attempts
    )

    reason = ""
    if not can_edit_signbank(request.user):
        reason = "Je mag deze opname bekijken, maar geen video indienen."
    elif pair is None or pair["ambiguous"]:
        reason = "Het paar ontbreekt of de koppeling moet worden nagekeken."
    elif awaiting_review or item.status == "REVIEW":
        reason = "Er staat al een video voor deze opname op controle."
    elif item.status == "CAPTURED":
        reason = (
            "De opname is gemaakt en goedgekeurd in de reeks. "
            "Het videobestand wacht op bulk-upload."
        )
    elif item.status not in {"UNPLANNED", "PLANNED"}:
        reason = "Deze opname is voltooid. Plan een heropname via de etymologielijst."

    return JsonResponse({
        "series": get_etymology_series_context(request, item),
        "recording": {
            "id": item.pk,
            "gloss": entry.gloss,
            "signbankId": entry.signbank_id,
            "pairNumber": workflow.pair_number,
            "status": item.status,
            "statusLabel": item.get_status_display(),
            "recordingBy": item.recording_by,
            "recordingDate": item.recording_date.isoformat() if item.recording_date else "",
            "text": item.text,
            "remarks": item.remarks,
            "updatedAt": item.updated_at.isoformat(),
            "detailUrl": reverse("signbank_detail", kwargs={"signbank_id": entry.signbank_id}),
        },
        "pair": pair,
        "relatedComments": related_recording_notes(entry.signbank_id, entry),
        "canSubmit": not reason,
        "blockReason": reason,
        "attempts": [
            {
                "id": attempt.pk,
                "videoUrl": attempt.video.url if attempt.video else "",
                "status": attempt.review_status,
                "statusLabel": attempt.get_review_status_display(),
                "remarks": attempt.review_remarks,
                "uploadedAt": attempt.uploaded_at.isoformat(),
                "reviewedAt": attempt.reviewed_at.isoformat() if attempt.reviewed_at else None,
            }
            for attempt in attempts
        ],
        "maxUploadBytes": 250 * 1024 * 1024,
        "csrfToken": get_token(request),
        "urls": {
            "list": reverse("etymology_recording_list"),
            "submit": reverse("submit_etymology_recording_video", kwargs={"recording_id": item.pk}),
            "vimeoPreview": reverse("signbank_vimeo_preview"),
        },
    })
