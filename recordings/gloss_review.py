"""Adapter voor de gedeelde React-videocontrole. Behoud het bestaande exportproces."""
from hashlib import sha256
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .models import RecordingItem
from .permissions import can_edit_signbank

STATUS = {"PENDING": "WACHT_OP_CONTROLE", "APPROVED": "GOEDGEKEURD", "REJECTED": "AFGEKEURD"}
# verwijderd stukje + waarom: zelfde statusnamen als bij voorbeeldzinnen.
# LABELS = dict(RecordingItem.VIDEO_REVIEW_CHOICES)
from .models import EtymologyVideoAttempt
LABELS = {value: EtymologyVideoAttempt.ReviewStatus[key].label for key, value in STATUS.items()}


def stamp(item):
    file = item.rejected_video if item.new_video_status == "AFGEKEURD" else item.new_video
    try:
        info = Path(file.path).stat()
        return file, info.st_mtime_ns, info.st_size
    except (OSError, ValueError):
        return file, None, None


def version(item, file, modified, size):
    value = (item.pk, item.new_video_status, file.name, modified, size)
    return sha256(repr(value).encode()).hexdigest()


@login_required
@require_GET
def listing(request):
    q = request.GET.get("q", "").strip()
    code = request.GET.get("status", "PENDING")
    if code not in STATUS:
        code = next((k for k, v in STATUS.items() if v == code), "PENDING")
    items = RecordingItem.objects.select_related("signbank_entry").filter(
        Q(new_video__gt="") | Q(rejected_video__gt=""))
    if q:
        items = items.filter(Q(gloss_id__icontains=q) | Q(signbank_entry__gloss__icontains=q)
            | Q(signbank_id__icontains=q) | Q(remarks__icontains=q) | Q(video_review_remarks__icontains=q)
            | Q(signbank_entry__mogelijke_vertaling__icontains=q))
    # Bepaal de juiste tab en pagina bij een rechtstreekse link.
    target = None
    raw = request.GET.get("item", "")
    if raw.isascii() and raw.isdigit() and len(raw) <= 18:
        target = items.filter(pk=int(raw), new_video_status__in=STATUS.values()).first()
        if target:
            code = next(key for key, value in STATUS.items() if value == target.new_video_status)
    counts = dict(items.values("new_video_status").annotate(n=Count("pk")).values_list("new_video_status", "n"))
    selected = items.filter(new_video_status=STATUS[code]).order_by("pk" if code == "PENDING" else "-pk")
    # verwijderd stukje + waarom: open de juiste pagina voor een gelinkte video.
    #     page = Paginator(selected, 25).get_page(request.GET.get("page"))
    number = request.GET.get("page")
    if target:
        before = {"pk__lt" if code == "PENDING" else "pk__gt": target.pk}
        number = selected.filter(**before).count() // 25 + 1
    page = Paginator(selected, 25).get_page(number)
    edit = can_edit_signbank(request.user)
    rows = []
    for item in page:
        entry = item.signbank_entry
        file, modified, size = stamp(item)
        pending = edit and code == "PENDING" and bool(size)
        old = item.old_video_url or item.signbank_video_url
        rows.append(dict(id=item.pk, signbankId=item.signbank_id, gloss=entry.gloss if entry else item.gloss_id,
            detailUrl=reverse("signbank_detail", args=[item.signbank_id]) if entry else None,
            newVideoUrl=file.url if size else "", currentVideos=[dict(id=item.pk, text=old)] if old else [],
            currentTexts=[dict(id=item.pk, text=entry.mogelijke_vertaling)] if entry and entry.mogelijke_vertaling else [],
            recordingText=item.remarks, status=code, statusLabel=LABELS[STATUS[code]],
            # verwijderd stukje + waarom: gebruik de werkelijke indiengegevens in plaats van opnamegegevens.
            #             reviewRemarks=item.video_review_remarks, uploadedBy="", uploadedAt=None, recordingBy=item.recording_by,
            reviewRemarks=item.video_review_remarks, uploadedBy=item.video_uploaded_by,
            uploadedAt=item.video_uploaded_at, recordingBy=item.recording_by,
            recordingDate=item.recording_date, labels=entry.labels if entry else "",
            signInfo=(f"Handvorm {entry.handvorm_begin or '—'} → {entry.handvorm_einde or '—'} · "
                      f"Locatie {entry.locatie_begin or '—'} → {entry.locatie_einde or '—'} · "
                      f"Woordenboek {'ja' if entry.in_woordenboek else 'nee'}") if entry else "",
            updatedAt=version(item, file, modified, size),
            approveUrl=reverse("gloss_decision", args=[item.pk, "approve"]),
            rejectUrl=reverse("gloss_decision", args=[item.pk, "reject"]),
            reopenUrl=reverse("gloss_decision", args=[item.pk, "reopen"]) if edit and code == "REJECTED" and size else "",
            sourceConflict="" if size else "Het videobestand ontbreekt in deze omgeving.",
            canApprove=pending, canReject=pending))
    return JsonResponse(dict(glossReview=True, rows=rows, query=q, status=code,
        tabs=[dict(value=k, label=LABELS[v], count=counts.get(v, 0)) for k, v in STATUS.items()],
        filteredCount=page.paginator.count, page=page.number, pageCount=page.paginator.num_pages,
        canReview=edit, hasSignbankIdentity=True, csrfToken=get_token(request),
        urls=dict(recordings=reverse("recording_list"))))


@login_required
@require_POST
@transaction.atomic
def decide(request, pk, decision):
    from .views import approve_new_video, reject_new_video, reopen_rejected_video

    def fail(message, status=409):
        return JsonResponse(dict(ok=False, error=message, outcomeUnknown=False), status=status)

    if not can_edit_signbank(request.user):
        return fail("Geen bewerkrechten.", 403)
    handlers = {"approve": approve_new_video, "reject": reject_new_video, "reopen": reopen_rejected_video}
    if decision not in handlers:
        return fail("Ongeldige beoordeling.", 400)
    item = get_object_or_404(RecordingItem.objects.select_for_update(), pk=pk)
    required = STATUS["REJECTED"] if decision == "reopen" else STATUS["PENDING"]
    file, modified, size = stamp(item)
    if (item.new_video_status != required or not size or
            request.POST.get("expected_updated_at") != version(item, file, modified, size)):
        return fail("De video is gewijzigd of ontbreekt. Vernieuw de lijst.")
    remarks = request.POST.get("remarks", "").strip()
    if len(remarks) > 5000 or (decision == "reject" and not remarks):
        return fail("Vul bij afkeuring een reden in. Maximaal 5000 tekens.", 400)
    # De bestaande handlers verzorgen ook het verplaatsen van afgekeurde bestanden.
    request.POST = request.POST.copy()
    request.POST["video_review_remarks"] = remarks
    handlers[decision](request, item.signbank_id)
    return JsonResponse(dict(ok=True, message={"approve": "Gebaar goedgekeurd.", "reject": "Gebaar afgekeurd.",
                                             "reopen": "Gebaar opnieuw klaargezet."}[decision]))
