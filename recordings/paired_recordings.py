"""Lever voorbeeldzinnen aan dezelfde React-schermen als etymologie."""
import json
from datetime import date
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, CharField, Count, Q, Value, When
from django.http import FileResponse, Http404, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .example_editor import attach_previews
from .models import (EtymologyRecording, EtymologyVideoAttempt, PairedAttempt,
                     RecordingSeries, RecordingSeriesItem, SignbankEntry)
from .paired_views import State, workflow
from .permissions import can_edit_signbank
from .recording_notes import related_recording_notes
from .services.paired_content_pairs import get_pairs
from .signbank_deletion import get_signbank_identity

READY = (State.PLANNED, State.REJECTED)
LABELS = dict(EtymologyRecording.Status.choices)
REVIEW = dict(EtymologyVideoAttempt.ReviewStatus.choices)


def fail(message, status=409):
    return JsonResponse(dict(success=False, ok=False, error=message, outcomeUnknown=False), status=status)


def url(name, *args):
    return reverse(name, args=args)


def filename(job):
    # Nieuwe paren krijgen pas bij goedkeuring een definitief Signbank-nummer.
    key = job.pair_number if job.pair_number is not None else f"nieuw{job.pk}"
    return f"{job.gloss}-vbz-{key}.mp4"


def source(job, cache):
    if job.pair_number is None:
        return dict(videos=[], texts=[], revision="", ambiguous=False), ""
    if job.signbank_id not in cache:
        try:
            cache[job.signbank_id] = {p["pairNumber"]: p for p in get_pairs(workflow.content, job.signbank_id)}
        except ValueError:
            cache[job.signbank_id] = {}
    pair = cache[job.signbank_id].get(job.pair_number)
    if not pair or pair["ambiguous"]:
        return None, "Dit voorbeeldzinpaar ontbreekt of is dubbel."
    attach_previews(pair)
    if job.state != State.APPROVED and pair["revision"] != job.revision:
        return pair, "Het voorbeeldzinpaar is gewijzigd sinds de planning."
    return pair, ""


def status(job):
    if job.state in READY:
        return "PLANNED" if job.recording_date else "UNPLANNED"
    return {State.CAPTURED: "CAPTURED", State.APPROVED: "COMPLETED"}.get(job.state, "REVIEW")


def row(job, pair, conflict):
    code = status(job)
    return dict(id=job.pk, signbankId=job.signbank_id, gloss=job.gloss, pairNumber=job.pair_number,
                status=code, statusLabel=LABELS[code], text=job.text, remarks=job.remarks,
                updatedAt=job.updated_at.isoformat(), recordingBy=job.recording_by,
                recordingDate=job.recording_date.isoformat() if job.recording_date else "",
                videos=pair["videos"] if pair else [], sourceMissing=bool(conflict),
                detailUrl=url("signbank_detail", job.signbank_id), filename=filename(job),
                etymologyUrl=url("signbank_examples") + "?" + urlencode({"q": job.gloss}),
                planUrl=url("example_plan", job.pk), recordingUrl=url("example_screen", job.pk),
                version=job.version,
                removeUrl=url("remove_from_recording_list", "voorbeeldzinnen", job.pk))


def tab_data(items, code, choices, page):
    counts = dict(items.values("bucket").annotate(n=Count("pk")).values_list("bucket", "n"))
    tabs = [dict(value=k, label=v, count=counts.get(k, 0)) for k, v in choices.items()]
    selected = items.filter(bucket=code)
    return selected, tabs, Paginator(selected, 25).get_page(page)


@login_required
@require_GET
def recordings(request):
    q = request.GET.get("q", "").strip()
    tab = request.GET.get("tab")
    if tab not in LABELS:
        tab = "UNPLANNED"
    base = workflow.jobs.filter(removed_from_list=False)
    jobs = base.annotate(bucket=Case(
        When(state__in=READY, recording_date=None, then=Value("UNPLANNED")),
        When(state__in=READY, then=Value("PLANNED")),
        When(state=State.CAPTURED, then=Value("CAPTURED")),
        When(state=State.APPROVED, then=Value("COMPLETED")),
        default=Value("REVIEW"), output_field=CharField()))
    if q:
        jobs = jobs.filter(Q(gloss__icontains=q) | Q(text__icontains=q) | Q(remarks__icontains=q)
                           | Q(recording_by__icontains=q) | Q(signbank_id__icontains=q))
    selected, tabs, page = tab_data(jobs.order_by("gloss", "pair_number", "pk"), tab, LABELS, request.GET.get("page"))
    cache = {}
    return JsonResponse(dict(examples=True, rows=[row(j, *source(j, cache)) for j in page],
        matchingItems=list(selected.values("id")[:501]), query=q, tab=tab, tabs=tabs,
        filteredCount=page.paginator.count, totalCount=base.count(), page=page.number,
        pageCount=page.paginator.num_pages, canEdit=can_edit_signbank(request.user), csrfToken=get_token(request),
        urls=dict(startSeries=url("example_start"), seriesList=url("recording_series_list"))))


@login_required
@require_POST
def plan(request, pk):
    if not can_edit_signbank(request.user):
        return fail("Geen bewerkrechten.", 403)
    job = get_object_or_404(workflow.jobs, pk=pk)
    name = request.POST.get("recording_by", "").strip()
    raw = request.POST.get("recording_date", "")
    try:
        day = date.fromisoformat(raw) if raw else None
    except ValueError:
        return fail("Ongeldige datum.", 400)
    if len(name) > 150:
        return fail("Naam te lang.", 400)
    if (job.state not in READY or job.updated_at.isoformat() != request.POST.get("expected_updated_at")
            or not workflow.change(job, recording_by=name, recording_date=day)):
        return fail("Opname gewijzigd. Vernieuw de lijst.")
    return JsonResponse(dict(success=True, message="Planning bijgewerkt."))


@login_required
@require_GET
def review(request):
    if not can_edit_signbank(request.user):
        return fail("Geen toegang tot videocontrole.", 403)
    q = request.GET.get("q", "").strip()
    code = request.GET.get("status")
    if code not in REVIEW:
        code = "PENDING"
    attempts = PairedAttempt.objects.select_related("job").filter(job__kind=workflow.content.key).annotate(
        bucket=Case(When(status="PENDING", job__state=State.SAVING, then=Value("CHECK_REQUIRED")),
                    default="status", output_field=CharField())).order_by("-uploaded_at", "-pk")
    if q:
        attempts = attempts.filter(Q(job__gloss__icontains=q) | Q(job__signbank_id__icontains=q)
                                   | Q(text__icontains=q) | Q(remarks__icontains=q) | Q(uploaded_by__icontains=q))
    _, tabs, page = tab_data(attempts, code, REVIEW, request.GET.get("page"))
    identity = bool(get_signbank_identity(request.user))
    rows, cache = [], {}
    for attempt in page:
        job = attempt.job
        pair, conflict = source(job, cache)
        pending = code == "PENDING" and job.state == State.REVIEW and attempt.video == job.video
        rows.append(dict(id=attempt.pk, recordingId=job.pk, gloss=job.gloss, signbankId=job.signbank_id,
            pairNumber=job.pair_number if job.pair_number is not None else "Nieuw",
            newVideoUrl=url("example_attempt", attempt.pk) if attempt.video else "",
            currentVideos=pair["videos"] if pair else [], currentTexts=pair["texts"] if pair else [],
            recordingText=attempt.text, status=code, statusLabel=REVIEW[code], reviewRemarks=attempt.remarks,
            uploadedAt=attempt.uploaded_at.isoformat(), uploadedBy=attempt.uploaded_by,
            reviewedAt=attempt.reviewed_at.isoformat() if attempt.reviewed_at else None,
            reviewedBy=attempt.reviewed_by, updatedAt=job.updated_at.isoformat(), published=job.published,
            approveUrl=url("paired_action"), rejectUrl=url("paired_action"), version=job.version,
            sourceConflict=conflict if pending else "", canApprove=pending and identity and not conflict,
            canReject=pending, detailUrl=url("signbank_detail", job.signbank_id)))
    return JsonResponse(dict(examples=True, rows=rows, query=q, status=code, tabs=tabs,
        filteredCount=page.paginator.count, page=page.number, pageCount=page.paginator.num_pages,
        canReview=True, hasSignbankIdentity=identity, csrfToken=get_token(request),
        urls=dict(list=url("examples_review"), recordings=url("examples_record"))))


@login_required
@require_GET
def attempt_video(request, pk):
    if not can_edit_signbank(request.user):
        raise Http404
    attempt = get_object_or_404(PairedAttempt, pk=pk, job__kind=workflow.content.key)
    path = (workflow.directory / attempt.video).resolve()
    if not path.is_file() or path.parent != workflow.directory.resolve():
        raise Http404
    response = FileResponse(path.open("rb"), content_type="video/mp4")
    response["Cache-Control"] = "private, no-store"
    return response


def navigate(target):
    return JsonResponse(dict(success=True, redirectUrl=target))


def screen_url(member):
    return url("example_screen", member.paired_recording_id) + "?series=" + str(member.series_id)


def ready_members(series):
    return series.items.filter(paired_recording__state__in=READY, processed=False, skipped=False).order_by("position")


@login_required
@require_POST
@transaction.atomic
def start(request):
    if not can_edit_signbank(request.user):
        return fail("Geen bewerkrechten.", 403)
    try:
        ids = json.loads(request.POST["recording_ids"])
        if not isinstance(ids, list) or not 1 <= len(ids) <= 500 or any(
                type(pk) is not int or not 0 < pk < 2**63 for pk in ids) or len(set(ids)) != len(ids):
            raise ValueError
    except (ValueError, KeyError):
        return fail("Selecteer 1 tot 500 opnames.", 400)
    jobs = workflow.jobs.select_for_update().filter(pk__in=ids, state__in=READY, removed_from_list=False)
    cache = {}
    if len(jobs) != len(ids) or any(source(j, cache)[1] for j in jobs):
        return fail("Een opname is gewijzigd. Vernieuw de selectie.")
    name = request.POST.get("name", "").strip() or "Voorbeeldzinnen"
    if len(name) > 255:
        return fail("Naam te lang.", 400)
    series = RecordingSeries.objects.create(kind="EXAMPLE", name=name)
    RecordingSeriesItem.objects.bulk_create([
        RecordingSeriesItem(series=series, paired_recording_id=pk, position=i) for i, pk in enumerate(ids)])
    return navigate(screen_url(series.items.first()))


@login_required
@require_GET
def screen(request, pk, data=False):
    job = get_object_or_404(workflow.jobs, pk=pk)
    if not data:
        return render(request, "recordings/paired_flow.html", {"screen_url": url("example_screen_data", pk)})
    pair, conflict = source(job, {})
    context = None
    editable = can_edit_signbank(request.user) and job.state in READY and not conflict
    if request.GET.get("series"):
        sid = request.GET["series"]
        if not sid.isdecimal() or len(sid) > 18:
            raise Http404
        series = get_object_or_404(RecordingSeries, pk=sid, kind="EXAMPLE")
        members = list(series.items.order_by("position"))
        member = next((m for m in members if m.paired_recording_id == pk), None)
        if not member:
            raise Http404
        done = sum(m.processed or m.skipped for m in members)
        active = series.status == "ACTIEF" and can_edit_signbank(request.user)
        pending = ready_members(series).first()
        context = dict(name=series.name, position=member.position + 1, total=len(members),
            approved=sum(m.processed and not m.skipped for m in members), skipped=sum(m.skipped for m in members),
            remaining=len(members)-done, progressPercentage=round(100*done/len(members)),
            previousUrl=screen_url(members[member.position-1]) if member.position else None,
            nextPendingUrl=screen_url(pending) if pending else None, currentSkipped=member.skipped,
            canApprove=bool(active and editable and pending == member), canStop=active,
            reportUrl=url("example_report", series.pk), stopUrl=url("example_series_action", series.pk, "stop"),
            approveUrl=url("example_capture", series.pk, pk, "approve"),
            skipUrl=url("example_capture", series.pk, pk, "skip"))
    entry = SignbankEntry.objects.filter(signbank_id=job.signbank_id).first()
    attempts = [
        dict(id=pk, remarks=remarks)
        for pk, remarks in job.attempts.exclude(remarks="").order_by("pk").values_list("pk", "remarks")
    ]
    return JsonResponse(dict(examples=True, recording=row(job, pair, conflict), pair=pair, series=context,
        relatedComments=related_recording_notes(job.signbank_id, entry), attempts=attempts,
        canSubmit=bool(editable), blockReason=conflict or ("" if editable else LABELS[status(job)]),
        csrfToken=get_token(request), urls=dict(list=url("examples_record"), submit=url("paired_action"))))


@login_required
@require_GET
def report(request, series_id, data=False):
    series = get_object_or_404(RecordingSeries, pk=series_id, kind="EXAMPLE")
    if not data:
        return render(request, "recordings/paired_flow.html", {"report_url": url("example_report_data", series_id)})
    members = list(series.items.select_related("paired_recording").order_by("position"))
    return JsonResponse(dict(examples=True, name=series.name, status=series.status, statusLabel=series.get_status_display(),
        processed=sum(m.processed or m.skipped for m in members), skipped=sum(m.skipped for m in members),
        total=len(members), canEdit=can_edit_signbank(request.user), csrfToken=get_token(request),
        items=[dict(id=m.pk, position=m.position+1, gloss=m.paired_recording.gloss,
                    pairNumber=m.paired_recording.pair_number, statusLabel=LABELS[status(m.paired_recording)],
                    processed=m.processed, skipped=m.skipped, screenUrl=screen_url(m)) for m in members],
        urls=dict(resume=url("example_series_action", series_id, "resume"),
                  restart=url("example_series_action", series_id, "restart"),
                  seriesList=url("recording_series_list"), recordingList=url("examples_record"))))


@login_required
@require_POST
@transaction.atomic
def series_action(request, series_id, action, pk=None):
    if not can_edit_signbank(request.user):
        return fail("Geen bewerkrechten.", 403)
    series = get_object_or_404(RecordingSeries.objects.select_for_update(), pk=series_id, kind="EXAMPLE")
    target = url("example_report", series_id)
    if pk is not None:
        pending = ready_members(series).first()
        if series.status != "ACTIEF" or not pending or pending.paired_recording_id != pk:
            return fail("Deze opname is niet meer aan de beurt.")
        job = get_object_or_404(workflow.jobs.select_for_update(), pk=pk)
        if action == "approve":
            _, conflict = source(job, {})
            if (conflict or request.POST.get("expected_updated_at") != job.updated_at.isoformat()
                    or request.POST.get("expected_revision") != job.revision or not job.text.strip()):
                return fail(conflict or "Controleer de vertaling en vernieuw de opname.")
            if not workflow.change(job, state=State.CAPTURED, captured_at=timezone.now()):
                return fail("De opname is gewijzigd.")
        elif action == "skip":
            remark = request.POST.get("remark", "").strip()
            if not 1 <= len(remark) <= 5000:
                return fail("Vul een reden voor het overslaan in.", 400)
            if not workflow.change(job, remarks=remark):
                return fail("De opname is gewijzigd.")
        else:
            raise Http404
        pending.skipped = action == "skip"
        pending.processed = True
        pending.save(update_fields=["processed", "skipped"])
    elif action == "stop":
        if series.status == "ACTIEF":
            series.status = "ONDERBROKEN"
            series.save(update_fields=["status", "updated_at"])
        return navigate(target)
    elif action == "restart":
        series.items.filter(paired_recording__state__in=READY).update(processed=False, skipped=False)
    elif action != "resume":
        raise Http404
    series.items.exclude(paired_recording__state__in=READY).update(processed=True)
    next_item = ready_members(series).first()
    series.status = "ACTIEF" if next_item else "VOLTOOID"
    series.current_index = next_item.position if next_item else series.items.count()
    series.completed_at = None if next_item else timezone.now()
    series.save()
    return navigate(screen_url(next_item) if next_item else target)
