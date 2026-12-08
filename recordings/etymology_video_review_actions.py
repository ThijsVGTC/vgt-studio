import logging
from io import StringIO

from django.core.management import call_command

from .signbank_deletion import get_signbank_identity
from .services.etymology_video_approval import (
    EtymologyApprovalConflict,
    replace_reviewed_etymology_video,
)

logger = logging.getLogger(__name__)
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST


from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    EtymologyVideoAttempt,
)
from .permissions import can_edit_signbank


@login_required
@require_POST
def etymology_video_reject(request, attempt_id):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {"ok": False, "error": "Je mag geen video's beoordelen."},
            status=403,
        )

    remarks = (request.POST.get("remarks") or "").strip()

    if not remarks:
        return JsonResponse(
            {
                "ok": False,
                "error": "Voeg een opmerking toe bij het afkeuren.",
            },
            status=400,
        )

    if len(remarks) > 5000:
        return JsonResponse(
            {
                "ok": False,
                "error": "De opmerking mag maximaal 5000 tekens bevatten.",
            },
            status=400,
        )

    try:
        expected_updated_at = parse_datetime(
            request.POST.get("expected_updated_at") or ""
        )
    except (ValueError, TypeError):
        expected_updated_at = None

    if (
        expected_updated_at is None
        or timezone.is_naive(expected_updated_at)
    ):
        return JsonResponse(
            {
                "ok": False,
                "error": "Vernieuw de gegevens voordat je verdergaat.",
            },
            status=400,
        )

    recording_id = (
        EtymologyVideoAttempt.objects
        .filter(pk=attempt_id)
        .values_list("recording_id", flat=True)
        .first()
    )

    if recording_id is None:
        return JsonResponse(
            {"ok": False, "error": "Deze videopoging bestaat niet meer."},
            status=404,
        )

    with transaction.atomic():
        recording = (
            EtymologyRecording.objects
            .select_for_update()
            .get(pk=recording_id)
        )

        attempt = (
            EtymologyVideoAttempt.objects
            .select_for_update()
            .get(pk=attempt_id)
        )

        workflow = (
            EtymologyPairWorkflow.objects
            .select_for_update()
            .select_related("signbank_entry")
            .get(pk=recording.workflow_id)
        )

        # Een herhaald verzoek mag geen dubbele opmerking toevoegen.
        if (
            attempt.review_status
            == EtymologyVideoAttempt.ReviewStatus.REJECTED
        ):
            return JsonResponse(
                {
                    "ok": True,
                    "message": "Deze video is al afgekeurd.",
                }
            )

        if (
            attempt.review_status
            != EtymologyVideoAttempt.ReviewStatus.PENDING
            or attempt.updated_at != expected_updated_at
            or recording.status != EtymologyRecording.Status.REVIEW
        ):
            return JsonResponse(
                {
                    "ok": False,
                    "error": (
                        "Deze opname is ondertussen gewijzigd. "
                        "Vernieuw de gegevens."
                    ),
                },
                status=409,
            )

        if (
            attempt.target_signbank_id
            != workflow.signbank_entry.signbank_id
            or attempt.target_pair_number != workflow.pair_number
        ):
            return JsonResponse(
                {
                    "ok": False,
                    "error": (
                        "De koppeling met het etymologiepaar is gewijzigd. "
                        "Controleer eerst de opname."
                    ),
                },
                status=409,
            )

        now = timezone.now()

        attempt.review_status = (
            EtymologyVideoAttempt.ReviewStatus.REJECTED
        )
        attempt.review_remarks = remarks
        attempt.reviewed_by = request.user
        attempt.reviewed_at = now
        attempt.save(
            update_fields=[
                "review_status",
                "review_remarks",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            ]
        )

        rejection_note = f"Afgekeurd bij videocontrole: {remarks}"

        recording.remarks = "\n\n".join(
            part
            for part in [
                (recording.remarks or "").strip(),
                rejection_note,
            ]
            if part
        )
        recording.status = EtymologyRecording.Status.UNPLANNED
        recording.recording_date = None
        recording.capture_approved_at = None
        recording.capture_pair_revision = ""
        recording.completed_at = None
        recording.save(
            update_fields=[
                "remarks",
                "status",
                "recording_date",
                "capture_approved_at",
                "capture_pair_revision",
                "completed_at",
                "updated_at",
            ]
        )

        workflow.status = EtymologyPairWorkflow.Status.QUEUED
        workflow.save(
            update_fields=["status", "updated_at"]
        )

    return JsonResponse(
        {
            "ok": True,
            "message": (
                "Video afgekeurd. De opmerking is opgeslagen "
                "en de opname staat opnieuw bij Ongepland."
            ),
        }
    )

def _approval_needs_check(attempt_id, started_at):
    try:
        EtymologyVideoAttempt.objects.filter(
            pk=attempt_id,
            review_status=EtymologyVideoAttempt.ReviewStatus.PROCESSING,
            review_started_at=started_at,
        ).update(
            review_status=EtymologyVideoAttempt.ReviewStatus.CHECK_REQUIRED,
            updated_at=timezone.now(),
        )
    except Exception:
        logger.exception(
            "Controlestatus opslaan mislukt: %s",
            attempt_id,
        )

    return JsonResponse(
        {
            "ok": False,
            "outcomeUnknown": True,
            "error": (
                "De goedkeuring kon niet volledig worden bevestigd. "
                "Vernieuw de lijst en controleer het resultaat in Signbank. "
                "Keur deze video niet opnieuw goed voordat dit is nagekeken."
            ),
        },
        status=503,
    )


@transaction.non_atomic_requests
@login_required
@require_POST
def etymology_video_approve(request, attempt_id):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {"ok": False, "error": "Je mag geen video's beoordelen."},
            status=403,
        )

    identity = get_signbank_identity(request.user)

    if identity is None:
        return JsonResponse(
            {
                "ok": False,
                "error": (
                    "Je account is niet gekoppeld aan "
                    "een actieve Signbank-gebruiker."
                ),
            },
            status=403,
        )

    remarks = (request.POST.get("remarks") or "").strip()

    if len(remarks) > 5000:
        return JsonResponse(
            {
                "ok": False,
                "error": "De opmerking mag maximaal 5000 tekens bevatten.",
            },
            status=400,
        )

    try:
        expected = parse_datetime(
            request.POST.get("expected_updated_at") or ""
        )
    except (ValueError, TypeError):
        expected = None

    if expected is None or timezone.is_naive(expected):
        return JsonResponse(
            {
                "ok": False,
                "error": "Vernieuw de gegevens voordat je verdergaat.",
            },
            status=400,
        )

    recording_id = (
        EtymologyVideoAttempt.objects
        .filter(pk=attempt_id)
        .values_list("recording_id", flat=True)
        .first()
    )

    if recording_id is None:
        return JsonResponse(
            {
                "ok": False,
                "error": "Deze videopoging bestaat niet meer.",
            },
            status=404,
        )

    started_at = timezone.now()

    # Leg eerst vast wie deze goedkeuring uitvoert.
    with transaction.atomic():
        recording = (
            EtymologyRecording.objects
            .select_for_update()
            .get(pk=recording_id)
        )

        attempt = (
            EtymologyVideoAttempt.objects
            .select_for_update()
            .get(pk=attempt_id)
        )

        workflow = (
            EtymologyPairWorkflow.objects
            .select_for_update()
            .select_related("signbank_entry")
            .get(pk=recording.workflow_id)
        )

        if (
            attempt.review_status
            == EtymologyVideoAttempt.ReviewStatus.APPROVED
        ):
            return JsonResponse(
                {
                    "ok": True,
                    "message": "Deze video is al goedgekeurd.",
                }
            )

        if (
            attempt.review_status
            != EtymologyVideoAttempt.ReviewStatus.PENDING
            or attempt.updated_at != expected
            or recording.status != EtymologyRecording.Status.REVIEW
            or attempt.target_signbank_id
            != workflow.signbank_entry.signbank_id
            or attempt.target_pair_number != workflow.pair_number
            or attempt.replacement_video_url
        ):
            return JsonResponse(
                {
                    "ok": False,
                    "error": (
                        "Deze opname is gewijzigd of wordt al verwerkt. "
                        "Vernieuw de gegevens."
                    ),
                },
                status=409,
            )

        claimed = EtymologyVideoAttempt.objects.filter(
            pk=attempt_id,
            review_status=EtymologyVideoAttempt.ReviewStatus.PENDING,
            updated_at=expected,
        ).update(
            review_status=EtymologyVideoAttempt.ReviewStatus.PROCESSING,
            review_started_at=started_at,
            reviewed_by=request.user,
            review_remarks=remarks,
            updated_at=started_at,
        )

        if claimed != 1:
            return JsonResponse(
                {
                    "ok": False,
                    "error": (
                        "Deze video wordt al beoordeeld. "
                        "Vernieuw de gegevens."
                    ),
                },
                status=409,
            )

        attempt.review_status = (
            EtymologyVideoAttempt.ReviewStatus.PROCESSING
        )
        attempt.review_started_at = started_at

    # Signbank en Studio hebben afzonderlijke databases.
    try:
        result = replace_reviewed_etymology_video(
            attempt,
            identity.signbank_id,
        )

    except EtymologyApprovalConflict as exc:
        # Signbank is niet gewijzigd: opnieuw bekijken blijft mogelijk.
        try:
            reset = EtymologyVideoAttempt.objects.filter(
                pk=attempt_id,
                review_status=EtymologyVideoAttempt.ReviewStatus.PROCESSING,
                review_started_at=started_at,
            ).update(
                review_status=EtymologyVideoAttempt.ReviewStatus.PENDING,
                review_started_at=None,
                reviewed_by=None,
                review_remarks="",
                previous_video_url="",
                replacement_video_url="",
                archived_video_path="",
                updated_at=timezone.now(),
            )

            if reset != 1:
                return _approval_needs_check(attempt_id, started_at)

        except Exception:
            logger.exception(
                "Goedkeuring terugzetten mislukt: %s",
                attempt_id,
            )
            return _approval_needs_check(attempt_id, started_at)

        return JsonResponse(
            {"ok": False, "error": str(exc)},
            status=409,
        )

    except Exception:
        logger.exception(
            "Vervanging in Signbank niet bevestigd: %s",
            attempt_id,
        )
        return _approval_needs_check(attempt_id, started_at)

    # Pas na een bevestigde vervanging de opname afronden.
    try:
        with transaction.atomic():
            recording = (
                EtymologyRecording.objects
                .select_for_update()
                .get(pk=recording_id)
            )

            attempt = (
                EtymologyVideoAttempt.objects
                .select_for_update()
                .get(pk=attempt_id)
            )

            workflow = (
                EtymologyPairWorkflow.objects
                .select_for_update()
                .select_related("signbank_entry")
                .get(pk=recording.workflow_id)
            )

            if (
                attempt.review_status
                != EtymologyVideoAttempt.ReviewStatus.PROCESSING
                or attempt.review_started_at != started_at
                or recording.status != EtymologyRecording.Status.REVIEW
                or attempt.target_signbank_id
                != workflow.signbank_entry.signbank_id
                or attempt.target_pair_number != workflow.pair_number
                or attempt.replacement_video_url != result["video_url"]
            ):
                raise RuntimeError(
                    "Opname gewijzigd tijdens de goedkeuring."
                )

            now = timezone.now()

            attempt.review_status = (
                EtymologyVideoAttempt.ReviewStatus.APPROVED
            )
            attempt.applied_video_url = result["video_url"]
            attempt.review_remarks = remarks
            attempt.reviewed_by = request.user
            attempt.reviewed_at = now
            attempt.save(
                update_fields=[
                    "review_status",
                    "applied_video_url",
                    "review_remarks",
                    "reviewed_by",
                    "reviewed_at",
                    "updated_at",
                ]
            )

            recording.status = EtymologyRecording.Status.COMPLETED
            recording.completed_at = now
            recording.save(
                update_fields=[
                    "status",
                    "completed_at",
                    "updated_at",
                ]
            )

            workflow.status = EtymologyPairWorkflow.Status.RECORDED
            workflow.save(
                update_fields=["status", "updated_at"]
            )

    except Exception:
        logger.exception(
            "Signbank bijgewerkt; afronden in Studio mislukt: %s",
            attempt_id,
        )
        return _approval_needs_check(attempt_id, started_at)

    warning = ""

    try:
        call_command(
            "sync_signbank",
            signbank_id=attempt.target_signbank_id,
            stdout=StringIO(),
            stderr=StringIO(),
        )

    except Exception:
        logger.exception(
            "Video goedgekeurd; lokale synchronisatie uitgesteld: %s",
            attempt_id,
        )
        warning = (
            "De video is goedgekeurd. Sommige overzichten worden bij "
            "de volgende Signbank-synchronisatie bijgewerkt."
        )

    return JsonResponse(
        {
            "ok": True,
            "message": (
                "Video goedgekeurd en vervangen in Signbank. "
                "De opname is voltooid."
            ),
            "warning": warning,
        }
    )