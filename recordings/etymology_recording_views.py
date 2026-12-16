import json

from datetime import date
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .etymology_list_data import get_etymology_list_rows
from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    SignbankEntry,
)
from .permissions import can_edit_signbank


@login_required
@require_POST
@csrf_protect
def add_etymology_recordings(request):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {
                "success": False,
                "error": "Je mag geen etymologieopnames toevoegen.",
            },
            status=403,
        )

    try:
        submitted = json.loads(request.POST.get("pairs", "[]"))

        if not isinstance(submitted, list) or not 1 <= len(submitted) <= 500:
            raise ValueError

        selected = set()

        for pair in submitted:
            signbank_id = pair["signbank_id"]
            pair_number = pair["pair_number"]

            if (
                type(signbank_id) is not int
                or type(pair_number) is not int
                or not 0 < signbank_id <= 2147483647
                or not 0 <= pair_number <= 2147483647
            ):
                raise ValueError

            selected.add((signbank_id, pair_number))

    except (ValueError, TypeError, KeyError):
        return JsonResponse(
            {
                "success": False,
                "error": "Selecteer tussen 1 en 500 geldige etymologieparen.",
            },
            status=400,
        )

    available = {
        (row["signbank_id"], row["pair_number"]): row
        for row in get_etymology_list_rows()
    }

    for key in selected:
        row = available.get(key)

        if not row or row["ambiguous"] or not row["can_open_gloss"]:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Een geselecteerd paar ontbreekt of heeft "
                        "een onduidelijke koppeling. Vernieuw de lijst."
                    ),
                },
                status=409,
            )

    added = 0
    existing = 0

    with transaction.atomic():
        entries = {
            entry.signbank_id: entry
            for entry in (
                SignbankEntry.objects
                .select_for_update()
                .filter(signbank_id__in={
                    signbank_id
                    for signbank_id, pair_number in selected
                })
            )
        }

        if any(signbank_id not in entries for signbank_id, _ in selected):
            return JsonResponse(
                {
                    "success": False,
                    "error": "Een gloss bestaat niet meer. Vernieuw de lijst.",
                },
                status=409,
            )

        for signbank_id, pair_number in sorted(selected):
            row = available[(signbank_id, pair_number)]

            workflow, _ = EtymologyPairWorkflow.objects.get_or_create(
                signbank_entry=entries[signbank_id],
                pair_number=pair_number,
                defaults={
                    "status": EtymologyPairWorkflow.Status.QUEUED,
                },
            )

            recording, created = (
                EtymologyRecording.objects
                .filter(status__in=["UNPLANNED", "PLANNED", "CAPTURED", "REVIEW"])
                .get_or_create(
                    workflow=workflow,
                    defaults={
                        "status": EtymologyRecording.Status.UNPLANNED,
                        "text": "\n\n".join(
                            text["text"]
                            for text in row["texts"]
                            if text["text"].strip()
                        ),
                    },
                )
            )

            if workflow.status != EtymologyPairWorkflow.Status.QUEUED:
                workflow.status = EtymologyPairWorkflow.Status.QUEUED
                workflow.save(update_fields=["status", "updated_at"])

            if recording.removed_from_list:
                recording.removed_from_list = False
                recording.save(update_fields=["removed_from_list"])
                added += 1
            elif created:
                added += 1
            else:
                existing += 1

    return JsonResponse({
        "success": True,
        "added": added,
        "existing": existing,
        "message": (
            f"{added} etymologiepaar(en) toegevoegd. "
            f"{existing} stonden al in de actieve opnamelijst."
        ),
    })

@login_required
@require_POST
@csrf_protect
def update_etymology_recording_plan(request, recording_id):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {"success": False, "error": "Je mag de planning niet wijzigen."},
            status=403,
        )

    name = request.POST.get("recording_by", "").strip()
    raw_date = request.POST.get("recording_date", "").strip()

    try:
        expected = parse_datetime(
            request.POST.get("expected_updated_at", "")
        )

        if expected is None or timezone.is_naive(expected):
            raise ValueError

        if raw_date and len(raw_date) != 10:
            raise ValueError

        planned_date = date.fromisoformat(raw_date) if raw_date else None

        if len(name) > 255:
            raise ValueError

    except (ValueError, TypeError):
        return JsonResponse(
            {
                "success": False,
                "error": "Controleer de naam en datum. Vernieuw zo nodig de lijst.",
            },
            status=400,
        )

    with transaction.atomic():
        item = get_object_or_404(
            EtymologyRecording.objects.select_for_update(),
            pk=recording_id,
        )

        if item.status not in {"UNPLANNED", "PLANNED"}:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Deze opname wacht op videocontrole of is voltooid. "
                        "De planning kan niet meer worden gewijzigd."
                    ),
                },
                status=409,
            )

        new_status = (
            EtymologyRecording.Status.PLANNED
            if planned_date
            else EtymologyRecording.Status.UNPLANNED
        )
        now = timezone.now()

        updated = EtymologyRecording.objects.filter(
            pk=item.pk,
            updated_at=expected,
            status__in=["UNPLANNED", "PLANNED", "CAPTURED", "REVIEW"],
        ).update(
            recording_by=name,
            recording_date=planned_date,
            status=new_status,
            updated_at=now,
        )

        if not updated:
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Deze opname is inmiddels gewijzigd. "
                        "Vernieuw de lijst en probeer opnieuw."
                    ),
                },
                status=409,
            )

        EtymologyPairWorkflow.objects.filter(
            pk=item.workflow_id,
        ).update(
            status=EtymologyPairWorkflow.Status.QUEUED,
            updated_at=now,
        )

    return JsonResponse({
        "success": True,
        "message": "Naam en opnameplanning opgeslagen.",
    })