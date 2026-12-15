from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.http import JsonResponse
from django.urls import reverse
# verwijderd stukje + waarom: lijst en filters delen.
# from .etymology_list_data import get_etymology_list_rows
from .etymology_list_data import paired_rows, ETYMOLOGY, EXAMPLE_SENTENCE
from .models import EtymologyPairWorkflow
from .permissions import can_edit_signbank
from django.middleware.csrf import get_token


@login_required
@require_GET
# verwijderd stukje + waarom: beide lijsten gebruiken dezelfde filters.
# def etymology_list(request):
def etymology_list(request, examples=False):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    content = request.GET.get("content", "").strip()
    publication = request.GET.get("publication", "").strip()
    sort = request.GET.get("sort", "gloss")
    direction = request.GET.get("dir", "asc")

    status_choices = list(EtymologyPairWorkflow.Status.choices)
    if examples:
        # verwijderd stukje + waarom: toon ook de handmatig gekozen werkstatussen.
        #         status_choices = [(k, v) for k, v in status_choices if k in {"ADDED", "PUBLISHED", "QUEUED"}]
        status_choices = [(k, v) for k, v in status_choices if k != "RECORDED"]
    valid_statuses = {value for value, label in status_choices}

    if status not in valid_statuses | {"", "unclassified"}:
        status = ""

    if content not in {"", "both", "video", "text"}:
        content = ""

    if publication not in {"", "yes", "no"}:
        publication = ""

    if sort not in {"gloss", "signbank_id", "status"}:
        sort = "gloss"

    direction = "desc" if direction == "desc" else "asc"

    # verwijderd stukje + waarom: geen lege glossen in de voorbeeldzinnenlijst.
    #     rows = get_etymology_list_rows()
    rows = paired_rows(EXAMPLE_SENTENCE if examples else ETYMOLOGY)
    total_count = len(rows)
    filtered = []

    for row in rows:
        has_video = any(
            video["text"].strip() for video in row["videos"]
        )
        has_text = any(
            text["text"].strip() for text in row["texts"]
        )

        search_text = " ".join([
            row["gloss"],
            str(row["signbank_id"]),
            *[text["text"] for text in row["texts"]],
        ]).casefold()

        if query and query.casefold() not in search_text:
            continue

        if status == "unclassified":
            if row["status"]:
                continue
        elif status and row["status"] != status:
            continue

        if content == "both" and not (has_video and has_text):
            continue
        if content == "video" and not (has_video and not has_text):
            continue
        if content == "text" and not (has_text and not has_video):
            continue

        if publication == "yes" and not row["published"]:
            continue
        if publication == "no" and row["published"]:
            continue

        filtered.append(row)

    def sort_key(row):
        primary = {
            "gloss": row["gloss"].casefold(),
            "signbank_id": row["signbank_id"],
            "status": row["status_label"].casefold(),
        }[sort]

        pair_number = row["pair_number"]
        if type(pair_number) is not int:
            pair_number = -1

        return primary, row["signbank_id"], pair_number

    filtered.sort(
        key=sort_key,
        reverse=direction == "desc",
    )

    page = Paginator(filtered, 25).get_page(
        request.GET.get("page", "1")
    )

    for row in page.object_list:
        if examples:
            from .example_editor import attach_previews
            attach_previews(row)
        row["detail_url"] = (
            reverse(
                "signbank_detail",
                kwargs={"signbank_id": row["signbank_id"]},
            )
            if row["can_open_gloss"]
            else None
        )

        row["edit_url"] = (
            reverse(
                # verwijderd stukje + waarom: open het juiste formulier.
                #                 "signbank_etymology_pairs",
                "paired_detail" if examples else "signbank_etymology_pairs",
                kwargs={"signbank_id": row["signbank_id"]},
            )
            if row["can_open_gloss"]
            else None
        )

        row["status_url"] = (
            reverse(
                # verwijderd stukje + waarom: status per type bewaren.
                #                 "etymology_update_status",
                "example_update_status" if examples else "etymology_update_status",
                kwargs={
                    "signbank_id": row["signbank_id"],
                    "pair_number": row["pair_number"],
                },
            )
            # verwijderd stukje + waarom: status van voorbeeldzinnen wordt afgeleid.
            #             if row["can_open_gloss"] and not row["ambiguous"]
            # verwijderd stukje + waarom: openstaande opnames bepalen zelf hun status.
            #             if not examples and row["can_open_gloss"] and not row["ambiguous"]
            if row["can_open_gloss"] and not row["ambiguous"]
            and not (examples and row["status"] == "QUEUED")
            else None
        )

    return JsonResponse({
        "canEdit": can_edit_signbank(request.user),
        "csrfToken": get_token(request),
        "rows": list(page.object_list),
        "totalCount": total_count,
        "filteredCount": len(filtered),
        "page": page.number,
        "pageCount": page.paginator.num_pages,
        "filters": {
            "q": query,
            "status": status,
            "content": content,
            "publication": publication,
        },
        "sort": sort,
        "direction": direction,
        "statusChoices": [
            {"value": value, "label": label}
            for value, label in status_choices
        ],
        "urls": {
            "vimeoPreview": reverse("signbank_vimeo_preview"),
            # verwijderd stukje + waarom: voorkom vermenging van opnamelijsten.
            #             "addRecordings": reverse("add_etymology_recordings"),
            "addRecordings": reverse("examples_bulk" if examples else "add_etymology_recordings"),
        },
    })

@login_required
@require_GET
def etymology_page(request):
    return render(
        request,
        "recordings/etymology_list.html",
    )