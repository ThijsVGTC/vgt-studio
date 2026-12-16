from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .etymology_list_data import get_etymology_list_rows
from .models import EtymologyRecording
from .permissions import can_edit_signbank


@login_required
@require_GET
def etymology_recording_list(request):
    return render(
        request,
        "recordings/etymology_recording_list.html",
    )


@login_required
@require_GET
def etymology_recording_data(request):
    query = request.GET.get("q", "").strip()
    tab = request.GET.get("tab", "UNPLANNED")

    choices = list(EtymologyRecording.Status.choices)

    if tab not in {value for value, label in choices}:
        tab = "UNPLANNED"

    base = EtymologyRecording.objects.filter(removed_from_list=False)
    items = base.select_related(
        "workflow__signbank_entry",
    )

    if query:
        search = (
            Q(workflow__signbank_entry__gloss__icontains=query)
            | Q(text__icontains=query)
            | Q(remarks__icontains=query)
            | Q(recording_by__icontains=query)
        )

        if query.isdigit() and len(query) <= 10:
            search |= Q(
                workflow__signbank_entry__signbank_id=int(query)
            )

        items = items.filter(search)

    counts = {
        row["status"]: row["total"]
        for row in items.values("status").annotate(total=Count("pk"))
    }

    selected = items.filter(status=tab).order_by(
        "workflow__signbank_entry__gloss",
        "workflow__pair_number",
        "pk",
    )

    page = Paginator(selected, 25).get_page(
        request.GET.get("page", "1")
    )

    source_pairs = {
        (row["signbank_id"], row["pair_number"]): row
        for row in get_etymology_list_rows()
    }

    rows = []

    for item in page.object_list:
        workflow = item.workflow
        entry = workflow.signbank_entry
        source = source_pairs.get(
            (entry.signbank_id, workflow.pair_number)
        )

        rows.append({
            "updatedAt": item.updated_at.isoformat(),
            "planUrl": reverse(
                "etymology_recording_update_plan",
                kwargs={"recording_id": item.pk},
            ),
            "recordingUrl": reverse(
                "etymology_recording_screen",
                kwargs={"recording_id": item.pk},
            ),
            "id": item.pk,
            "removeUrl": reverse("remove_from_recording_list", args=["etymologie", item.pk]),
            "signbankId": entry.signbank_id,
            "gloss": entry.gloss,
            "pairNumber": workflow.pair_number,
            "status": item.status,
            "statusLabel": item.get_status_display(),
            "recordingBy": item.recording_by,
            "recordingDate": (
                item.recording_date.isoformat()
                if item.recording_date
                else ""
            ),
            "text": item.text,
            "remarks": item.remarks,
            "videos": source["videos"] if source else [],
            "sourceMissing": source is None,
            "detailUrl": reverse(
                "signbank_detail",
                kwargs={"signbank_id": entry.signbank_id},
            ),
            "etymologyUrl": (
                reverse("signbank_etymology_list")
                + "?"
                + urlencode({"q": entry.gloss})
            ),
        })

    return JsonResponse({
        "rows": rows,
        "matchingItems": [
            {"id": pk}
            for pk in selected.values_list("pk", flat=True)
        ],
        "query": query,
        "tab": tab,
        "tabs": [
            {
                "value": value,
                "label": label,
                "count": counts.get(value, 0),
            }
            for value, label in choices
        ],
        "filteredCount": page.paginator.count,
        "totalCount": base.count(),
        "page": page.number,
        "pageCount": page.paginator.num_pages,
        "canEdit": can_edit_signbank(request.user),
        "csrfToken": get_token(request),
        "urls": {
            "vimeoPreview": reverse("signbank_vimeo_preview"),
            "startSeries": reverse("start_etymology_series"),
            "seriesList": reverse("recording_series_list"),
        },
    })