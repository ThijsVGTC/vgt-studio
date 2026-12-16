"""API voor de macOS-opnamestudio, met de bestaande videocontrole als bestemming."""
import json
import os
from functools import wraps
from uuid import UUID

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core import signing
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt, csrf_protect
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import paired_recordings
from .etymology_bulk_upload_views import upload_gloss
from .etymology_recording_upload_views import submit_etymology_video
from .models import AllowedGoogleEmail, CaptureUpload, EtymologyRecording, RecordingSeries, RecordingSeriesItem
from .paired_views import State, workflow
from .permissions import can_edit_signbank
from .services.signbank_etymology_pairs import get_etymology_pairs

TOKEN_SCOPE = "vgt-studio.capture.v1"
TOKEN_LIFETIME = 8 * 60 * 60
MAX_BYTES = 250 * 1024 * 1024
OPEN = {"pending", "retake"}
READY_ETYMOLOGY = {EtymologyRecording.Status.UNPLANNED, EtymologyRecording.Status.PLANNED}


def signing_key():
    key = os.environ.get("VGT_CAPTURE_SIGNING_KEY", "")
    return key if len(key) >= 43 else None


def authorized(user):
    return bool(user and user.is_active and can_edit_signbank(user)
                and AllowedGoogleEmail.objects.filter(email__iexact=user.email.strip(), active=True).exists())


def failure(message, status):
    return JsonResponse({"error": message}, status=status)


@login_required
@csrf_protect
@never_cache
@require_http_methods(["GET", "POST"])
def token_page(request):
    if not authorized(request.user):
        return failure("Je mag geen opnamereeksen uitvoeren.", 403)
    key = signing_key()
    if not key:
        return failure("De beheerder moet Capture eerst configureren.", 503)
    token = ""
    if request.method == "POST":
        token = signing.dumps({"user": request.user.pk, "scope": TOKEN_SCOPE}, salt=TOKEN_SCOPE, key=key)
    return render(request, "recordings/capture_token.html", {"token": token})


def capture_auth(view):
    @wraps(view)
    def authenticated(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        scheme, _, value = header.partition(" ")
        if scheme.lower() != "bearer" or not value or len(value) > 1024:
            return failure("Meld de Mac-app aan via VGT Studio.", 401)
        key = signing_key()
        if not key:
            return failure("De beheerder moet Capture eerst configureren.", 503)
        try:
            payload = signing.loads(value, salt=TOKEN_SCOPE, max_age=TOKEN_LIFETIME, key=key, fallback_keys=[])
            if payload["scope"] != TOKEN_SCOPE:
                return failure("Dit token is niet geldig voor Capture.", 401)
            user = get_user_model().objects.filter(pk=payload["user"], is_active=True).first()
        except (signing.BadSignature, KeyError, TypeError, ValueError):
            return failure("Het Capture-token is ongeldig of verlopen.", 401)
        if not authorized(user):
            return failure("Je mag geen opnamereeksen uitvoeren.", 403)
        request.user = user
        return view(request, *args, **kwargs)
    return authenticated


def valid_filename(filename):
    return (len(filename.encode("utf-8")) <= 200 and not filename.startswith(".")
            and not any(char in '/\\:"' or not char.isprintable() for char in filename))


def describe(member):
    if member.recording_item_id:
        item = member.recording_item
        gloss = item.gloss_id.strip()
        filename = f"{gloss}-{item.signbank_id}.mp4"
        if not gloss or not valid_filename(filename):
            filename = f"{item.signbank_id}.mp4"
        if item.removed_from_list:
            status = "blocked"
        elif item.new_video:
            status = "approved" if item.new_video_status == "GOEDGEKEURD" else "submitted"
        elif item.new_video_status == "AFGEKEURD" or item.recording_workflow_status == "REJECTED":
            status = "retake"
        elif member.processed and item.review_status == "OPGENOMEN":
            status = "pending"
        elif member.processed:
            status = "blocked"
        else:
            status = "pending"
        note = item.video_review_remarks if status == "retake" else item.remarks
        prompt, seconds = gloss, 8
    elif member.paired_recording_id:
        item = member.paired_recording
        filename = paired_recordings.filename(item)
        prompt, seconds, note = item.text.strip(), 15, item.remarks
        if item.removed_from_list or not prompt:
            status = "blocked"
        elif item.state == State.REJECTED:
            status = "retake"
        elif item.state in (*paired_recordings.READY, State.CAPTURED):
            status = "pending"
        elif item.state == State.APPROVED:
            status = "approved"
        else:
            status = "submitted"
    else:
        item = member.etymology_recording
        reference = item.workflow
        gloss = reference.signbank_entry.gloss
        filename = f"{gloss}-ety-{reference.pair_number}.mp4"
        prompt, seconds, note = item.text.strip() or f"Etymologie van {gloss}", 25, item.remarks
        if item.removed_from_list:
            status = "blocked"
        elif item.status in (*READY_ETYMOLOGY, EtymologyRecording.Status.CAPTURED):
            status = "pending"
        elif item.status == EtymologyRecording.Status.COMPLETED:
            status = "approved"
        else:
            status = "submitted"

    if member.skipped:
        status = "skipped"
    if not valid_filename(filename):
        status, filename = "blocked", f"studio-{member.pk}.mp4"
        note = "De opname heeft een ongeldige bestandsnaam in VGT Studio."
    return {
        "id": str(member.pk), "prompt": prompt or str(item), "filename": filename, "seconds": seconds,
        "status": status, "note": (note or "").strip(), "uploadPath": reverse("capture_upload", args=[member.pk]),
    }


MEMBER_RELATED = ("recording_item", "paired_recording", "etymology_recording__workflow__signbank_entry")


@never_cache
@require_GET
@capture_auth
def list_series(request):
    query = RecordingSeries.objects.order_by("-created_at").prefetch_related(
        "items__recording_item", "items__paired_recording",
        "items__etymology_recording__workflow__signbank_entry",
    )
    return JsonResponse({"series": [
        {"id": str(series.pk), "title": f"{series} · {series.get_kind_display()}",
         "items": [describe(member) for member in series.items.all()]}
        for series in query
    ]})


def result(receipt):
    return JsonResponse({"itemId": str(receipt.member_id), "filename": receipt.filename, "status": "submitted"})


def service_result(response):
    payload = json.loads(response.content)
    if response.status_code != 200 or not payload.get("success"):
        if not payload.get("error"):
            details = [entry["message"] for field in payload.get("errors", {}).values() for entry in field]
            return failure(" ".join(details) or "VGT Studio kon de video niet verwerken.", response.status_code)
        return response
    return None


def submit_member(request, member, uploaded, filename):
    if member.recording_item_id:
        return service_result(upload_gloss(uploaded, filename, request.user.get_username()))
    if member.paired_recording_id:
        job = member.paired_recording
        _, problem = paired_recordings.source(job, {})
        if problem:
            return failure(problem, 409)
        fields = {"source_type": "upload", "text": job.text}
        try:
            submitted = workflow.submit(request, job, bulk=job.state == State.CAPTURED, fields=fields)
        except ValueError as exc:
            return failure(str(exc), 400)
        return None if submitted else failure("De voorbeeldzin is ondertussen gewijzigd.", 409)

    job = member.etymology_recording
    source = job.workflow
    signbank_id = source.signbank_entry.signbank_id
    pair = next((entry for entry in get_etymology_pairs(signbank_id)
                 if entry["pairNumber"] == source.pair_number), None)
    if pair is None or pair["ambiguous"]:
        return failure("Het etymologiepaar ontbreekt of is dubbel.", 409)
    fields = {"source_type": "upload", "expected_revision": pair["revision"],
              "expected_updated_at": job.updated_at.isoformat()}
    return service_result(submit_etymology_video(request, job.pk, fields=fields,
                                                allow_captured=True))


def update_progress(series, member):
    member.processed = True
    member.skipped = False
    member.save(update_fields=["processed", "skipped"])
    following = series.items.filter(processed=False).first()
    series.status = "ACTIEF" if following else "VOLTOOID"
    series.current_index = following.position if following else series.items.count()
    series.completed_at = None if following else timezone.now()
    series.save(update_fields=["status", "current_index", "completed_at", "updated_at"])


@csrf_exempt
@never_cache
@require_POST
@capture_auth
def upload(request, member_id):
    try:
        key = UUID(request.headers.get("Idempotency-Key", ""))
    except ValueError:
        return failure("Een geldige opname-ID ontbreekt.", 400)

    # Kijk eerst naar het ontvangstbewijs, zodat een netwerkretry ook na reeksafronding werkt.
    previous = CaptureUpload.objects.filter(pk=key).first()
    if previous:
        return (result(previous) if previous.member_id == member_id and previous.user_id == request.user.pk
                else failure("Deze opname-ID is al in gebruik.", 409))
    uploaded = request.FILES.get("video")
    if uploaded is None or not 0 < uploaded.size <= MAX_BYTES:
        return failure("Kies een MP4-bestand van maximaal 250 MB.", 400)
    if uploaded.read(12)[4:8] != b"ftyp":
        return failure("Het bestand is geen MP4.", 400)
    uploaded.seek(0)
    try:
        with transaction.atomic():
            stub = get_object_or_404(RecordingSeriesItem, pk=member_id)
            # Volg de vergrendelvolgorde van de webworkflow per opnametype.
            target = stub.recording_item or stub.paired_recording or stub.etymology_recording
            if stub.etymology_recording_id:
                type(target).objects.select_for_update().get(pk=target.pk)
            series = RecordingSeries.objects.select_for_update().get(pk=stub.series_id)
            if not stub.etymology_recording_id:
                type(target).objects.select_for_update().get(pk=target.pk)
            member = RecordingSeriesItem.objects.select_related(*MEMBER_RELATED).get(pk=member_id)
            previous = CaptureUpload.objects.filter(pk=key).first()
            if previous:
                return (result(previous) if previous.member_id == member_id and previous.user_id == request.user.pk
                        else failure("Deze opname-ID is al in gebruik.", 409))
            item = describe(member)
            if item["status"] not in OPEN:
                return failure("De opdracht kan niet meer worden opgenomen. Vernieuw de reeks.", 409)
            if uploaded.name != item["filename"]:
                return failure("De bestandsnaam komt niet overeen met de opnameopdracht.", 409)
            receipt = CaptureUpload.objects.create(pk=key, member=member, user=request.user, filename=item["filename"])
            problem = submit_member(request, member, uploaded, item["filename"])
            if problem is not None:
                transaction.set_rollback(True)
                return problem
            update_progress(series, member)
    except Http404:
        return failure("Deze opnameopdracht bestaat niet meer.", 404)
    except IntegrityError:
        previous = CaptureUpload.objects.filter(pk=key, member_id=member_id, user=request.user).first()
        if previous:
            return result(previous)
        return failure("De opname-ID of opnameopdracht is ondertussen gewijzigd.", 409)
    return result(receipt)
