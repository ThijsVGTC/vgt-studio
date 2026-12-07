import csv
import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

from .views import get_filtered_signbank_entries


def serialize_export_entry(entry):
    categories = [
        value
        for value in [
            entry.categorie_1,
            entry.categorie_2,
            entry.categorie_3,
            entry.categorie_4,
            entry.categorie_5,
        ]
        if value and str(value).strip() not in {"", "0", "1"}
    ]

    return {
        "signbank_id": entry.signbank_id,
        "gloss_id": entry.gloss,
        "video_url": entry.video_url,
        "mogelijke_vertalingen": entry.mogelijke_vertaling,
        "varianten": entry.variants,
        "categorieen": categories,
        "in_woordenboek": entry.in_woordenboek,
    }


def csv_value(value):
    if isinstance(value, list):
        return json.dumps(value, ensure_ascii=False)

    # Voorkom dat Excel tekst als een formule uitvoert.
    if isinstance(value, str) and value.lstrip().startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + value

    return value


@login_required
@require_GET
def signbank_list_export(request):
    export_format = request.GET.get("export_format", "json")

    if export_format not in {"json", "csv"}:
        return HttpResponse(
            "Kies json of csv.",
            status=400,
            content_type="text/plain; charset=utf-8",
        )

    entries = get_filtered_signbank_entries(request)
    rows = [
        serialize_export_entry(entry)
        for entry in entries.iterator()
    ]

    if export_format == "json":
        response = JsonResponse(
            rows,
            safe=False,
            json_dumps_params={"ensure_ascii": False, "indent": 2},
        )
    else:
        response = HttpResponse(
            content_type="text/csv; charset=utf-8"
        )
        response.write("\ufeff")

        writer = csv.writer(response, delimiter=";")
        fields = [
            "signbank_id",
            "gloss_id",
            "video_url",
            "mogelijke_vertalingen",
            "varianten",
            "categorieen",
            "in_woordenboek",
        ]
        writer.writerow(fields)

        for row in rows:
            writer.writerow([
                csv_value(row[field])
                for field in fields
            ])

    response["Content-Disposition"] = (
        f'attachment; filename="signbank-export.{export_format}"'
    )
    return response