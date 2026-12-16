import json

from django.contrib.auth.decorators import login_required
from django.db import connection, transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import EtymologyRecording, PairedRecording, RecordingItem
from .permissions import can_edit_signbank
from .services.paired_content_types import EXAMPLE_SENTENCE


@login_required
@require_POST
def remove_from_recording_list(request, kind, pk):
    if not can_edit_signbank(request.user):
        return JsonResponse({"error": "Je hebt geen rechten om opnames te verwijderen."}, status=403)

    lists = {
        "gebaar": RecordingItem.objects.all(),
        "etymologie": EtymologyRecording.objects.all(),
        "voorbeeldzinnen": PairedRecording.objects.filter(kind=EXAMPLE_SENTENCE.key),
    }
    recordings = lists.get(kind)
    if recordings is None or not recordings.filter(pk=pk).update(removed_from_list=True):
        return JsonResponse({"error": "Deze opname is niet gevonden."}, status=404)

    return JsonResponse({"success": True})


@login_required
@require_POST
def remove_selected_gloss_recordings(request):
    if not can_edit_signbank(request.user):
        return JsonResponse({"error": "Je hebt geen rechten om opnames te verwijderen."}, status=403)

    try:
        submitted_ids = json.loads(request.POST.get("recording_ids", "[]"))
        if not isinstance(submitted_ids, list) or not submitted_ids or any(
            type(pk) is not int or not 1 <= pk <= 2**63 - 1 for pk in submitted_ids
        ):
            raise ValueError
    except (ValueError, RecursionError):
        return JsonResponse({"error": "Selecteer minstens één geldige gebaaropname."}, status=400)

    ids = sorted(set(submitted_ids))
    batch_size = connection.features.max_query_params or len(ids)
    with transaction.atomic():
        for start in range(0, len(ids), batch_size):
            RecordingItem.objects.filter(
                pk__in=ids[start:start + batch_size],
                removed_from_list=False,
            ).update(removed_from_list=True)

    return JsonResponse({"success": True})
