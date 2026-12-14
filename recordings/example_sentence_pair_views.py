# verwijderd stukje + waarom: de gedeelde detail- en actieroutes verzorgen de controle en opslag.
# import logging
#
# from django.contrib.auth.decorators import login_required
# from django.core.exceptions import ValidationError
# from django.core.management import call_command
# from django.http import JsonResponse
# from django.middleware.csrf import get_token
# from django.shortcuts import get_object_or_404
# from django.urls import reverse
# from django.views.decorators.csrf import csrf_protect
# from django.views.decorators.http import require_GET, require_POST
#
# from .example_sentence_forms import ExampleSentencePairForm
# from .models import SignbankEntry
# from .permissions import can_edit_signbank
# from .signbank_deletion import get_signbank_identity
# from .services.signbank_example_sentence_pairs import (
#     create_example_sentence_pair,
#     get_example_sentence_pairs,
# )
# from .services.video_processing import prepare_signbank_video
#
# logger = logging.getLogger(__name__)
#
#
# def pair_error(message, status=400, *, unknown=False):
#     return JsonResponse({
#         "success": False,
#         "error": message,
#         "outcomeUnknown": unknown,
#     }, status=status)
#
#
# @login_required
# @require_GET
# def example_sentence_pairs(request, signbank_id):
#     get_object_or_404(SignbankEntry, signbank_id=signbank_id)
#
#     try:
#         pairs = get_example_sentence_pairs(signbank_id)
#     except ValueError as exc:
#         return pair_error(str(exc), 404)
#
#     return JsonResponse({
#         "success": True,
#         "pairs": pairs,
#         "canEdit": can_edit_signbank(request.user),
#         "csrfToken": get_token(request),
#         "createUrl": reverse(
#             "signbank_create_example_sentence_pair",
#             kwargs={"signbank_id": signbank_id},
#         ),
#         "maxUploadBytes": 250 * 1024 * 1024,
#     })
#
#
# @login_required
# @require_POST
# @csrf_protect
# def create_example_sentence_pair_view(request, signbank_id):
#     if not can_edit_signbank(request.user):
#         return pair_error("Je mag geen voorbeeldzinnen toevoegen.", 403)
#
#     get_object_or_404(SignbankEntry, signbank_id=signbank_id)
#
#     identity = get_signbank_identity(request.user)
#     if identity is None:
#         return pair_error(
#             "Je account is niet gekoppeld aan een actieve Signbank-gebruiker.",
#             403,
#         )
#
#     form = ExampleSentencePairForm(request.POST, request.FILES)
#     if not form.is_valid():
#         return JsonResponse({
#             "success": False,
#             "errors": form.errors.get_json_data(),
#             "outcomeUnknown": False,
#         }, status=400)
#
#     data = form.cleaned_data
#     if data["pair_number"] is not None or data["source_type"] == "keep":
#         return pair_error(
#             "Voor een nieuwe voorbeeldzin zijn een video-upload "
#             "of cameraopname vereist."
#         )
#
#     try:
#         with prepare_signbank_video(data["video"]) as prepared:
#             pair_number = create_example_sentence_pair(
#                 signbank_id=signbank_id,
#                 prepared_video_path=prepared,
#                 text=data["text"],
#                 signbank_user_id=identity.signbank_id,
#                 published=data["published"],
#             )
#
#     except ValidationError as exc:
#         return pair_error(" ".join(exc.messages))
#
#     except ValueError as exc:
#         return pair_error(str(exc))
#
#     except Exception:
#         logger.exception(
#             "Opslaan van voorbeeldzin voor %s niet bevestigd.",
#             signbank_id,
#         )
#         return pair_error(
#             "Opslaan kon niet worden bevestigd. "
#             "Heropen eerst de lijst voordat je opnieuw opslaat.",
#             500,
#             unknown=True,
#         )
#
#     warning = ""
#
#     try:
#         call_command(
#             "sync_signbank",
#             signbank_id=signbank_id,
#             verbosity=0,
#         )
#     except Exception:
#         logger.exception(
#             "Voorbeeldzin opgeslagen; Studio-lijst nog niet bijgewerkt."
#         )
#         warning = (
#             "Het paar is opgeslagen. "
#             "Het Studio-overzicht is nog niet bijgewerkt."
#         )
#
#     return JsonResponse({
#         "success": True,
#         "pairNumber": pair_number,
#         "message": "Voorbeeldzinpaar opgeslagen.",
#         "warning": warning,
#     })
