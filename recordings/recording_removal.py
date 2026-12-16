from django.contrib.auth.decorators import login_required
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
