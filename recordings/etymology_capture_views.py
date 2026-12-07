import re

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .etymology_series_views import error, navigate
from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    EtymologyVideoAttempt,
    RecordingSeries,
)
from .permissions import can_edit_signbank
from .services.etymology_series import (
    EtymologySeriesConflict,
    mark_etymology_series_processed,
    report_url,
)
from .services.signbank_etymology_pairs import get_etymology_pairs


@login_required
@require_POST
@csrf_protect
def approve_etymology_capture(request, series_id, recording_id):
    if not can_edit_signbank(request.user):
        return error("Je mag deze opname niet goedkeuren.", 403)

    revision = request.POST.get("expected_revision", "")

    try:
        expected = parse_datetime(
            request.POST.get("expected_updated_at", "")
        )
        if (
            expected is None
            or timezone.is_naive(expected)
            or not re.fullmatch(r"[0-9a-f]{64}", revision)
        ):
            raise ValueError
    except (ValueError, TypeError):
        return error("Heropen het opnamescherm voordat je goedkeurt.")

    original = get_object_or_404(
        EtymologyRecording.objects.select_related(
            "workflow__signbank_entry"
        ),
        pk=recording_id,
    )

    workflow = original.workflow
    pair = next(
        (
            pair
            for pair in get_etymology_pairs(
                workflow.signbank_entry.signbank_id
            )
            if pair["pairNumber"] == workflow.pair_number
        ),
        None,
    )

    if pair is None or pair["ambiguous"] or pair["revision"] != revision:
        return error(
            "Het etymologiepaar is gewijzigd of ontbreekt. "
            "Heropen het opnamescherm.",
            409,
        )

    try:
        with transaction.atomic():
            item = get_object_or_404(
                EtymologyRecording.objects.select_for_update(),
                pk=recording_id,
            )
            series = get_object_or_404(
                RecordingSeries.objects.select_for_update(),
                pk=series_id,
                kind="ETYMOLOGY",
            )
            member = get_object_or_404(
                series.items,
                etymology_recording_id=item.pk,
            )

            # Een herhaald verzoek mag geen tweede goedkeuring maken.
            if member.processed:
                if member.skipped:
                    return error(
                        "Deze reeksregel is al overgeslagen.",
                        409,
                    )
                progress = mark_etymology_series_processed(
                    request,
                    item,
                    series_id=series.pk,
                )
                return navigate(
                    request,
                    progress["nextUrl"]
                    if progress
                    else report_url(series.pk),
                )

            if series.status != "ACTIEF":
                return error("Hervat eerst de opnamereeks.", 409)

            if item.workflow_id != workflow.pk:
                return error("De opnamekoppeling is gewijzigd.", 409)

            if EtymologyVideoAttempt.objects.filter(
                recording=item,
                review_status__in=[
                    "PENDING", "PROCESSING", "CHECK_REQUIRED",
                ],
            ).exists():
                return error(
                    "Er staat al een video voor deze opname op controle.",
                    409,
                )

            now = timezone.now()

            updated = EtymologyRecording.objects.filter(
                pk=item.pk,
                status__in=["UNPLANNED", "PLANNED"],
                updated_at=expected,
            ).update(
                status=EtymologyRecording.Status.CAPTURED,
                capture_approved_at=now,
                capture_pair_revision=revision,
                updated_at=now,
            )

            if not updated:
                return error(
                    "Deze opname is inmiddels gewijzigd. "
                    "Heropen het scherm.",
                    409,
                )

            EtymologyPairWorkflow.objects.filter(
                pk=workflow.pk,
            ).update(
                status=EtymologyPairWorkflow.Status.QUEUED,
                updated_at=now,
            )

            progress = mark_etymology_series_processed(
                request,
                item,
                series_id=series.pk,
            )

            if progress is None:
                raise EtymologySeriesConflict(
                    "De reeks is niet meer actief."
                )

    except EtymologySeriesConflict as exc:
        return error(str(exc), 409)

    return navigate(request, progress["nextUrl"])


@login_required
@require_POST
@csrf_protect
def skip_etymology_capture(request, series_id, recording_id):
    if not can_edit_signbank(request.user):
        return error("Je mag deze opname niet overslaan.", 403)

    remark = request.POST.get("remark", "").strip()

    if not remark or len(remark) > 5000:
        return error("Vul een opmerking van maximaal 5000 tekens in.")

    try:
        with transaction.atomic():
            item = get_object_or_404(
                EtymologyRecording.objects.select_for_update(),
                pk=recording_id,
            )
            series = get_object_or_404(
                RecordingSeries.objects.select_for_update(),
                pk=series_id,
                kind="ETYMOLOGY",
            )
            member = get_object_or_404(
                series.items,
                etymology_recording_id=item.pk,
            )

            if member.processed and not member.skipped:
                return error(
                    "Deze reeksregel is al goedgekeurd.",
                    409,
                )

            if series.status != "ACTIEF":
                return error("Hervat eerst de opnamereeks.", 409)

            # Bewaar de opmerking slechts eenmaal bij een herhaald verzoek.
            if not member.processed:
                note = (
                    f"Overgeslagen in reeks #{series.pk}: {remark}"
                )
                remarks = "\n\n".join(
                    value for value in [item.remarks, note] if value
                )

                EtymologyRecording.objects.filter(
                    pk=item.pk,
                ).update(
                    remarks=remarks,
                    updated_at=timezone.now(),
                )

            progress = mark_etymology_series_processed(
                request,
                item,
                skipped=True,
                series_id=series.pk,
            )

            if progress is None:
                raise EtymologySeriesConflict(
                    "Deze opname hoort niet bij een actieve reeks."
                )

    except EtymologySeriesConflict as exc:
        return error(str(exc), 409)

    return navigate(request, progress["nextUrl"])
