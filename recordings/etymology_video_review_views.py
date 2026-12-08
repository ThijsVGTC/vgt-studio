import logging

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .models import EtymologyVideoAttempt
from .permissions import can_edit_signbank
from .services.signbank_etymology_pairs import get_etymology_pairs
from .signbank_deletion import get_signbank_identity


logger = logging.getLogger(__name__)


@login_required
@require_GET
def etymology_video_review(request):
    return render(
        request,
        "recordings/etymology_video_review.html",
    )


@login_required
@require_GET
def etymology_video_review_data(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "PENDING")

    choices = list(EtymologyVideoAttempt.ReviewStatus.choices)

    if status not in {value for value, label in choices}:
        status = "PENDING"

    attempts = EtymologyVideoAttempt.objects.select_related(
        "recording__workflow__signbank_entry",
        "uploaded_by",
        "reviewed_by",
    )

    if query:
        search = (
            Q(recording__workflow__signbank_entry__gloss__icontains=query)
            | Q(recording__text__icontains=query)
            | Q(review_remarks__icontains=query)
        )

        if query.isdigit() and len(query) <= 10:
            search |= Q(target_signbank_id=int(query))

        attempts = attempts.filter(search)

    counts = {
        row["review_status"]: row["total"]
        for row in attempts.values("review_status").annotate(
            total=Count("pk")
        )
    }

    selected = attempts.filter(
        review_status=status,
    ).order_by("-uploaded_at", "-pk")

    page = Paginator(selected, 10).get_page(
        request.GET.get("page", "1")
    )

    can_review = can_edit_signbank(request.user)
    identity = (
        get_signbank_identity(request.user)
        if can_review
        else None
    )

    source_cache = {}
    rows = []

    for attempt in page.object_list:
        recording = attempt.recording
        workflow = recording.workflow
        entry = workflow.signbank_entry
        signbank_id = attempt.target_signbank_id

        if signbank_id not in source_cache:
            try:
                source_cache[signbank_id] = (
                    get_etymology_pairs(signbank_id),
                    "",
                )
            except Exception:
                logger.exception(
                    "Etymologie ophalen mislukt voor Signbank-ID %s",
                    signbank_id,
                )
                source_cache[signbank_id] = (
                    [],
                    "De huidige gegevens in Signbank konden "
                    "niet worden opgehaald.",
                )

        pairs, source_error = source_cache[signbank_id]

        pair = next(
            (
                pair for pair in pairs
                if pair["pairNumber"] == attempt.target_pair_number
            ),
            None,
        )

        conflict = source_error

        if not conflict:
            if (
                entry.signbank_id != signbank_id
                or workflow.pair_number != attempt.target_pair_number
            ):
                conflict = "De opnamekoppeling is inmiddels gewijzigd."
            elif pair is None:
                conflict = "Dit etymologiepaar bestaat niet meer."
            elif pair["ambiguous"]:
                conflict = "De koppeling van video en tekst moet worden nagekeken."
            elif pair["revision"] != attempt.expected_pair_revision:
                conflict = (
                    "Het etymologiepaar is sinds het opnemen gewijzigd. "
                    "Goedkeuren is geblokkeerd totdat dit is nagekeken."
                )

        pending = attempt.review_status == "PENDING"

        rows.append({
            "id": attempt.pk,
            "recordingId": recording.pk,
            "gloss": entry.gloss,
            "signbankId": signbank_id,
            "pairNumber": attempt.target_pair_number,
            "newVideoUrl": (
                attempt.video.url if attempt.video else ""
            ),
            "currentVideos": pair["videos"] if pair else [],
            "currentTexts": pair["texts"] if pair else [],
            "recordingText": recording.text,
            "status": attempt.review_status,
            "statusLabel": attempt.get_review_status_display(),
            "reviewRemarks": attempt.review_remarks,
            "uploadedAt": attempt.uploaded_at.isoformat(),
            "uploadedBy": (
                attempt.uploaded_by.get_username()
                if attempt.uploaded_by
                else ""
            ),
            "reviewedAt": (
                attempt.reviewed_at.isoformat()
                if attempt.reviewed_at
                else None
            ),
            "reviewedBy": (
                attempt.reviewed_by.get_username()
                if attempt.reviewed_by
                else ""
            ),
            "updatedAt": attempt.updated_at.isoformat(),
            "approveUrl": reverse(
                "etymology_video_approve",
                kwargs={"attempt_id": attempt.pk},
            ),
            "rejectUrl": reverse(
                "etymology_video_reject",
                kwargs={"attempt_id": attempt.pk},
            ),
            "sourceConflict": conflict if pending else "",
            "canApprove": (
                can_review
                and identity is not None
                and pending
                and not conflict
                and recording.status == "REVIEW"
            ),
            "canReject": (
                can_review
                and pending
                and recording.status == "REVIEW"
            ),
            "detailUrl": reverse(
                "signbank_detail",
                kwargs={"signbank_id": entry.signbank_id},
            ),
        })

    return JsonResponse({
        "rows": rows,
        "query": query,
        "status": status,
        "tabs": [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
            }
            for value, label in choices
        ],
        "filteredCount": page.paginator.count,
        "page": page.number,
        "pageCount": page.paginator.num_pages,
        "canReview": can_review,
        "hasSignbankIdentity": identity is not None,
        "csrfToken": get_token(request),
        "urls": {
            "list": reverse("etymology_video_review"),
            "recordings": reverse("etymology_recording_list"),
            "vimeoPreview": reverse("signbank_vimeo_preview"),
        },
    })