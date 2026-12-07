from urllib.parse import urlencode

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from recordings.models import RecordingSeries
from recordings.permissions import can_edit_signbank


SESSION_KEY = "etymology_recording_series_id"
READY_STATUSES = ("UNPLANNED", "PLANNED")


class EtymologySeriesConflict(ValueError):
    pass


def screen_url(recording_id, series_id=None):
    url = reverse("etymology_recording_screen", kwargs={"recording_id": recording_id})
    return url + "?" + urlencode({"series": series_id}) if series_id else url


def report_url(series_id):
    return reverse("etymology_series_report", kwargs={"series_id": series_id})


def get_etymology_series_context(request, recording):
    series_id = request.GET.get("series") or request.session.get(SESSION_KEY)
    if not series_id:
        return None
    try:
        series_id = int(series_id)
        if not 0 < series_id <= 9223372036854775807:
            return None
    except (ValueError, TypeError):
        return None

    series = RecordingSeries.objects.filter(pk=series_id, kind="ETYMOLOGY").first()
    if series is None:
        return None

    members = list(series.items.order_by("position"))
    index = next(
        (index for index, member in enumerate(members)
         if member.etymology_recording_id == recording.pk),
        None,
    )
    if index is None:
        return None

    current = members[index]
    pending = next((member for member in members if not member.processed), None)
    editable = can_edit_signbank(request.user) and series.status == "ACTIEF"

    approved = sum(
        member.processed and not member.skipped
        for member in members
    )
    skipped = sum(member.skipped for member in members)
    remaining = sum(not member.processed for member in members)
    percentage = (
        round((approved + skipped) / len(members) * 100, 1)
        if members
        else 0
    )

    return {
        "id": series.pk,
        "name": series.name or f"Opnamereeks {series.pk}",
        "status": series.status,
        "statusLabel": series.get_status_display(),
        "position": index + 1,
        "total": len(members),
        "processed": sum(member.processed for member in members),
        "skipped": sum(member.skipped for member in members),
        "currentProcessed": current.processed,
        "currentSkipped": current.skipped,
        "canStop": editable,
        "canSkip": editable and not current.processed and recording.status in READY_STATUSES,
        "previousUrl": screen_url(members[index - 1].etymology_recording_id, series.pk) if index else None,
        "nextUrl": screen_url(members[index + 1].etymology_recording_id, series.pk) if index + 1 < len(members) else None,
        "nextPendingUrl": screen_url(pending.etymology_recording_id, series.pk) if pending else None,
        "reportUrl": report_url(series.pk),
        "stopUrl": reverse("etymology_series_stop", kwargs={"series_id": series.pk}),
        "skipUrl": reverse("etymology_series_skip", kwargs={"series_id": series.pk, "recording_id": recording.pk}),
        "approved": approved,
        "remaining": remaining,
        "progressPercentage": percentage,
        "canApprove": (
            editable
            and not current.processed
            and recording.status in READY_STATUSES
        ),
        "approveUrl": reverse(
            "etymology_series_approve_capture",
            kwargs={
                "series_id": series.pk,
                "recording_id": recording.pk,
            },
        ),
    }


@transaction.atomic
def mark_etymology_series_processed(request, recording, *, skipped=False, series_id=None):
    if not series_id:
        return None
    try:
        series_id = int(series_id)
        if not 0 < series_id <= 9223372036854775807:
            raise ValueError
    except (ValueError, TypeError):
        raise EtymologySeriesConflict("De reeksverwijzing is ongeldig. Heropen het opnamescherm.")

    series = (
        RecordingSeries.objects.select_for_update()
        .filter(pk=series_id, kind="ETYMOLOGY", status="ACTIEF").first()
    )
    if series is None:
        return None

    member = series.items.filter(etymology_recording_id=recording.pk).first()
    if member is None:
        return None

    if skipped and recording.status not in READY_STATUSES:
        raise EtymologySeriesConflict("Deze opname is al ingediend of voltooid. Vernieuw het scherm.")

    if not member.processed:
        member.processed = True
        member.skipped = skipped
        member.save(update_fields=["processed", "skipped"])

    following = series.items.filter(processed=False, position__gt=member.position).order_by("position").first()
    if following is None:
        following = series.items.filter(processed=False).order_by("position").first()

    complete = following is None
    series.current_index = following.position if following else member.position
    if complete:
        series.status = "VOLTOOID"
        series.completed_at = timezone.now()
    series.save(update_fields=["current_index", "status", "completed_at", "updated_at"])

    return {
        "id": series.pk,
        "complete": complete,
        "nextUrl": screen_url(following.etymology_recording_id, series.pk) if following else report_url(series.pk),
        "reportUrl": report_url(series.pk),
    }
