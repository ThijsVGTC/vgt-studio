import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .etymology_list_data import get_etymology_list_rows
from .models import EtymologyRecording, RecordingSeries, RecordingSeriesItem
from .permissions import can_edit_signbank
from .services.etymology_series import (
    EtymologySeriesConflict, READY_STATUSES, SESSION_KEY,
    mark_etymology_series_processed, report_url, screen_url,
)


def error(message, status=400):
    return JsonResponse({"success": False, "error": message}, status=status)


def navigate(request, url):
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"success": True, "redirectUrl": url})
    return redirect(url)


@login_required
@require_POST
@csrf_protect
def start_etymology_series(request):
    if not can_edit_signbank(request.user):
        return error("Je mag geen opnamereeks starten.", 403)

    name = request.POST.get("name", "").strip()
    try:
        raw_ids = json.loads(request.POST.get("recording_ids", "[]"))
        if not isinstance(raw_ids, list) or not 1 <= len(raw_ids) <= 500:
            raise ValueError
        if any(type(value) is not int or not 0 < value <= 9223372036854775807 for value in raw_ids):
            raise ValueError
        ids = list(dict.fromkeys(raw_ids))
        if len(name) > 255:
            raise ValueError
    except (ValueError, TypeError):
        return error("Kies 1 tot 500 opnames en een reeksnaam van maximaal 255 tekens.")

    valid_pairs = {
        (row["signbank_id"], row["pair_number"])
        for row in get_etymology_list_rows()
        if row["can_open_gloss"] and not row["ambiguous"]
    }

    with transaction.atomic():
        recordings = (
            EtymologyRecording.objects.select_for_update()
            .filter(removed_from_list=False)
            .select_related("workflow__signbank_entry").in_bulk(ids)
        )
        if len(recordings) != len(ids):
            return error("Een opname bestaat niet meer. Vernieuw de lijst.", 409)

        for item in recordings.values():
            key = (item.workflow.signbank_entry.signbank_id, item.workflow.pair_number)
            if item.status not in READY_STATUSES or key not in valid_pairs:
                return error("Een opname is niet meer beschikbaar voor deze reeks. Vernieuw de lijst.", 409)

        series = RecordingSeries.objects.create(
            name=name, kind="ETYMOLOGY", status="ACTIEF", current_index=0,
        )
        RecordingSeriesItem.objects.bulk_create([
            RecordingSeriesItem(series=series, etymology_recording=recordings[pk], position=index)
            for index, pk in enumerate(ids)
        ])

    request.session[SESSION_KEY] = series.pk
    return navigate(request, screen_url(ids[0], series.pk))


@login_required
@require_GET
def etymology_series_report(request, series_id):
    get_object_or_404(RecordingSeries, pk=series_id, kind="ETYMOLOGY")
    return render(request, "recordings/etymology_series_report.html", {"series_id": series_id})


@login_required
@require_GET
def etymology_series_report_data(request, series_id):
    series = get_object_or_404(RecordingSeries, pk=series_id, kind="ETYMOLOGY")
    members = list(series.items.select_related("etymology_recording__workflow__signbank_entry").order_by("position"))
    return JsonResponse({
        "id": series.pk,
        "name": series.name or f"Opnamereeks {series.pk}",
        "status": series.status,
        "statusLabel": series.get_status_display(),
        "total": len(members),
        "processed": sum(item.processed for item in members),
        "skipped": sum(item.skipped for item in members),
        "canEdit": can_edit_signbank(request.user),
        "csrfToken": get_token(request),
        "items": [
            {
                "id": member.pk,
                "position": member.position + 1,
                "gloss": member.etymology_recording.workflow.signbank_entry.gloss,
                "pairNumber": member.etymology_recording.workflow.pair_number,
                "statusLabel": member.etymology_recording.get_status_display(),
                "processed": member.processed,
                "skipped": member.skipped,
                "screenUrl": screen_url(member.etymology_recording_id, series.pk),
            }
            for member in members
        ],
        "urls": {
            "resume": reverse("etymology_series_resume", kwargs={"series_id": series.pk}),
            "restart": reverse("etymology_series_restart", kwargs={"series_id": series.pk}),
            "seriesList": reverse("recording_series_list"),
            "recordingList": reverse("etymology_recording_list"),
        },
    })


def resume_series(request, series_id, *, restart=False):
    if not can_edit_signbank(request.user):
        return error("Je mag deze opnamereeks niet starten.", 403)

    with transaction.atomic():
        series = get_object_or_404(
            RecordingSeries.objects.select_for_update(), pk=series_id, kind="ETYMOLOGY",
        )

        if series.status == "VOLTOOID" and not restart:
            return navigate(request, report_url(series.pk))

        ready = series.items.filter(etymology_recording__status__in=READY_STATUSES)
        if restart:
            ready.update(processed=False, skipped=False)
            series.current_index = 0

        # Opnames die buiten deze reeks zijn ingediend, niet opnieuw laten indienen.
        series.items.filter(
            processed=False,
            etymology_recording__status__in=[
                "CAPTURED", "REVIEW", "COMPLETED",
            ],        
            ).update(processed=True, skipped=False)

        pending = ready.filter(processed=False).order_by("position")
        member = pending.filter(position__gte=series.current_index).first() or pending.first()

        if member is None:
            series.status = "VOLTOOID"
            series.completed_at = timezone.now()
            series.save(update_fields=["status", "completed_at", "updated_at"])
            target = report_url(series.pk)
        else:
            series.status = "ACTIEF"
            series.current_index = member.position
            series.completed_at = None
            series.save(update_fields=["status", "current_index", "completed_at", "updated_at"])
            target = screen_url(member.etymology_recording_id, series.pk)

    request.session[SESSION_KEY] = series.pk
    return navigate(request, target)


@login_required
@require_POST
@csrf_protect
def etymology_series_resume(request, series_id):
    return resume_series(request, series_id)


@login_required
@require_POST
@csrf_protect
def etymology_series_restart(request, series_id):
    return resume_series(request, series_id, restart=True)


@login_required
@require_POST
@csrf_protect
def etymology_series_stop(request, series_id):
    if not can_edit_signbank(request.user):
        return error("Je mag deze reeks niet onderbreken.", 403)
    get_object_or_404(RecordingSeries, pk=series_id, kind="ETYMOLOGY")
    RecordingSeries.objects.filter(pk=series_id, kind="ETYMOLOGY", status="ACTIEF").update(
        status="ONDERBROKEN", updated_at=timezone.now(),
    )
    if request.session.get(SESSION_KEY) == series_id:
        request.session.pop(SESSION_KEY, None)
    return navigate(request, report_url(series_id))


@login_required
@require_POST
@csrf_protect
def etymology_series_skip(request, series_id, recording_id):
    if not can_edit_signbank(request.user):
        return error("Je mag deze opname niet overslaan.", 403)
    try:
        with transaction.atomic():
            recording = get_object_or_404(
                EtymologyRecording.objects.select_for_update(), pk=recording_id,
            )
            progress = mark_etymology_series_processed(request, recording, skipped=True, series_id=series_id)
            if progress is None:
                return error("Deze opname hoort niet bij een actieve reeks.", 409)
    except EtymologySeriesConflict as exc:
        return error(str(exc), 409)

    return navigate(request, progress["nextUrl"])
