import logging
from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.files import File
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .etymology_recording_upload_forms import (
    EtymologyRecordingUploadForm,
)
from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    EtymologyVideoAttempt,
)
from .permissions import can_edit_signbank
from .services.signbank_etymology_pairs import get_etymology_pairs
from .services.video_processing import prepare_signbank_video


logger = logging.getLogger(__name__)


class UploadConflict(ValueError):
    pass


@login_required
@require_POST
@csrf_protect
def submit_etymology_recording_video(request, recording_id):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {
                "success": False,
                "outcomeUnknown": False,
                "error": "Je mag geen etymologievideo indienen.",
            },
            status=403,
        )

    return submit_etymology_video(request, recording_id)


def submit_etymology_video(request, recording_id, *, fields=None, allow_captured=False):
    ready = {EtymologyRecording.Status.UNPLANNED, EtymologyRecording.Status.PLANNED}
    if allow_captured:
        ready.add(EtymologyRecording.Status.CAPTURED)

    form = EtymologyRecordingUploadForm(
        request.POST if fields is None else fields,
        request.FILES,
    )

    if not form.is_valid():
        return JsonResponse(
            {
                "success": False,
                "outcomeUnknown": False,
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    data = form.cleaned_data

    item = get_object_or_404(
        EtymologyRecording.objects.select_related(
            "workflow__signbank_entry"
        ),
        pk=recording_id,
    )

    workflow = item.workflow
    signbank_id = workflow.signbank_entry.signbank_id
    pair_number = workflow.pair_number
    attempt = None

    try:
        if item.status not in ready:
            raise UploadConflict(
                "Deze opname is al ingediend of voltooid. "
                "Vernieuw de opnamelijst."
            )

        pair = next(
            (
                pair for pair in get_etymology_pairs(signbank_id)
                if pair["pairNumber"] == pair_number
            ),
            None,
        )

        if pair is None or pair["ambiguous"]:
            raise UploadConflict(
                "Het etymologiepaar ontbreekt of de koppeling "
                "moet worden nagekeken."
            )

        if item.status == EtymologyRecording.Status.CAPTURED and (
            not item.capture_approved_at or item.capture_pair_revision != pair["revision"]
        ):
            raise UploadConflict("Het paar is sinds de opname gewijzigd of de goedkeuring ontbreekt.")

        if pair["revision"] != data["expected_revision"]:
            raise UploadConflict(
                "Het etymologiepaar is gewijzigd. "
                "Heropen het opnamescherm voordat je indient."
            )

        with prepare_signbank_video(data["video"]) as prepared:
            with transaction.atomic():
                current = (
                    EtymologyRecording.objects
                    .select_for_update()
                    .get(pk=item.pk)
                )

                if (
                    current.status not in ready
                    or current.updated_at != data["expected_updated_at"]
                    or current.workflow_id != workflow.pk
                ):
                    raise UploadConflict(
                        "De opname is inmiddels gewijzigd. "
                        "Heropen het opnamescherm."
                    )

                if EtymologyVideoAttempt.objects.filter(
                    recording=current,
                    review_status__in=[
                        "PENDING", "PROCESSING", "CHECK_REQUIRED",
                    ],
                ).exists():
                    raise UploadConflict(
                        "Er staat al een video voor deze opname "
                        "op controle."
                    )

                attempt = EtymologyVideoAttempt(
                    recording=current,
                    source_type=data["source_type"].upper(),
                    target_signbank_id=signbank_id,
                    target_pair_number=pair_number,
                    expected_pair_revision=data["expected_revision"],
                    uploaded_by=request.user,
                )

                with prepared.open("rb") as video_file:
                    attempt.video.save(
                        f"{uuid4().hex}.mp4",
                        File(video_file),
                        save=False,
                    )

                attempt.save()

                now = timezone.now()

                EtymologyRecording.objects.filter(
                    pk=current.pk,
                ).update(
                    status=EtymologyRecording.Status.REVIEW,
                    updated_at=now,
                )

                EtymologyPairWorkflow.objects.filter(
                    pk=workflow.pk,
                ).update(
                    status=EtymologyPairWorkflow.Status.QUEUED,
                    updated_at=now,
                )

    except ValueError as exc:
        return JsonResponse(
            {
                "success": False,
                "outcomeUnknown": False,
                "error": str(exc),
            },
            status=409 if isinstance(exc, UploadConflict) else 400,
        )

    except Exception:
        logger.exception(
            "Indienen etymologievideo niet bevestigd voor opname %s",
            recording_id,
        )

        return JsonResponse(
            {
                "success": False,
                "outcomeUnknown": True,
                "error": (
                    "Geen opslagbevestiging ontvangen. "
                    "Controleer de opnamelijst voordat je opnieuw indient."
                ),
            },
            status=500,
        )

    return JsonResponse({
        "success": True,
        "attemptId": attempt.pk,
        "recordingStatus": EtymologyRecording.Status.REVIEW,
        "message": "Video ingediend voor videocontrole.",
    })