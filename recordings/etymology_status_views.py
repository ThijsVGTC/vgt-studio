from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .models import (
    EtymologyPairWorkflow,
    EtymologyRecording,
    SignbankEntry,
)
from .permissions import can_edit_signbank
from .services.signbank_etymology_pairs import get_etymology_pairs


@login_required
@require_POST
@csrf_protect
def etymology_update_status(request, signbank_id, pair_number):
    if not can_edit_signbank(request.user):
        return JsonResponse(
            {"success": False, "error": "Je mag de status niet wijzigen."},
            status=403,
        )

    new_status = request.POST.get("status", "")
    expected_status = request.POST.get("expected_status")

    manual_statuses = {
        EtymologyPairWorkflow.Status.ADDED,
        EtymologyPairWorkflow.Status.DISCUSS,
        EtymologyPairWorkflow.Status.APPROVED,
    }

    if new_status not in manual_statuses or expected_status is None:
        return JsonResponse(
            {"success": False, "error": "Ongeldige statuskeuze."},
            status=400,
        )

    entry = get_object_or_404(
        SignbankEntry,
        signbank_id=signbank_id,
    )

    pair = next(
        (
            item for item in get_etymology_pairs(signbank_id)
            if item["pairNumber"] == pair_number
        ),
        None,
    )

    if pair is None or pair["ambiguous"]:
        return JsonResponse(
            {
                "success": False,
                "error": "Dit paar ontbreekt of de koppeling moet worden nagekeken.",
            },
            status=409,
        )

    with transaction.atomic():
        workflow = (
            EtymologyPairWorkflow.objects
            .select_for_update()
            .filter(signbank_entry=entry, pair_number=pair_number)
            .first()
        )

        current_status = (
            workflow.status
            if workflow
            else (
                EtymologyPairWorkflow.Status.PUBLISHED
                if pair["published"]
                else ""
            )
        )

        if current_status != expected_status:
            return JsonResponse(
                {
                    "success": False,
                    "error": "De status is inmiddels gewijzigd. Heropen het venster.",
                },
                status=409,
            )

        if workflow and EtymologyRecording.objects.filter(
            workflow=workflow,
            status__in=["UNPLANNED", "PLANNED", "CAPTURED", "REVIEW"],
        ).exists():
            return JsonResponse(
                {
                    "success": False,
                    "error": (
                        "Dit paar heeft een actieve opnameopdracht. "
                        "Werk die bij via de etymologieopnamelijst."
                    ),
                },
                status=409,
            )

        if workflow is None:
            workflow, created = (
                EtymologyPairWorkflow.objects.get_or_create(
                    signbank_entry=entry,
                    pair_number=pair_number,
                    defaults={"status": new_status},
                )
            )

            if not created:
                return JsonResponse(
                    {
                        "success": False,
                        "error": "De status is inmiddels gewijzigd. Heropen het venster.",
                    },
                    status=409,
                )
        else:
            updated = EtymologyPairWorkflow.objects.filter(
                pk=workflow.pk,
                status=current_status,
                updated_at=workflow.updated_at,
            ).update(
                status=new_status,
                updated_at=timezone.now(),
            )

            if not updated:
                return JsonResponse(
                    {
                        "success": False,
                        "error": "De status is inmiddels gewijzigd. Heropen het venster.",
                    },
                    status=409,
                )

    return JsonResponse({
        "success": True,
        "status": new_status,
        "statusLabel": EtymologyPairWorkflow.Status(new_status).label,
    })

@login_required
@require_POST
@csrf_protect
@transaction.atomic
def example_update_status(request, signbank_id, pair_number):
    from .etymology_list_data import paired_rows, EXAMPLE_SENTENCE
    from .models import PairEditorialStatus

    def fail(message, code=409):
        return JsonResponse(dict(success=False, error=message), status=code)

    if not can_edit_signbank(request.user):
        return fail("Je mag de status niet wijzigen.", 403)
    status = request.POST.get("status")
    if status not in {"ADDED", "DISCUSS", "APPROVED"}:
        return fail("Ongeldige werkstatus.", 400)
    get_object_or_404(SignbankEntry.objects.select_for_update(), signbank_id=signbank_id)
    row = next((r for r in paired_rows(EXAMPLE_SENTENCE, signbank_id)
                if r["pair_number"] == pair_number), None)
    if (not row or row["ambiguous"] or row["status"] == "QUEUED"
            or request.POST.get("expected_status") != row["status"]
            or request.POST.get("editorial_revision") != row["editorial_revision"]):
        return fail("Het paar of de werkstatus is gewijzigd. Vernieuw de lijst.")
    saved, _ = PairEditorialStatus.objects.update_or_create(
        kind=EXAMPLE_SENTENCE.key, signbank_id=signbank_id, pair_number=pair_number,
        defaults=dict(status=status, revision=row["editorial_revision"]))
    return JsonResponse(dict(success=True, status=status, statusLabel=saved.get_status_display()))
