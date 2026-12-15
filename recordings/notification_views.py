from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from .models import StudioNotification


def notifications_for(user):
    email = (user.email or "").strip().lower()

    if not email:
        return StudioNotification.objects.none()

    return StudioNotification.objects.filter(
        recipient_email__iexact=email,
    )


@login_required
@require_GET
def notification_list(request):
    notifications = notifications_for(request.user)
    page = Paginator(notifications, 20).get_page(
        request.GET.get("page", "1")
    )

    items = []

    for notification in page.object_list:
        target = (
            # verwijderd stukje + waarom: de melding opent de bijbehorende lijst.
            #             reverse("signbank_etymology_list")
            reverse("signbank_examples" if notification.event_key.startswith("example:") else "signbank_etymology_list")
            + "?"
            + urlencode({"q": notification.gloss})
        )

        items.append({
            "id": notification.pk,
            "message": notification.message,
            "gloss": notification.gloss,
            "pairNumber": notification.pair_number,
            "createdAt": notification.created_at.isoformat(),
            "isRead": notification.read_at is not None,
            "targetUrl": target,
            "readUrl": reverse(
                "notification_mark_read",
                kwargs={"notification_id": notification.pk},
            ),
        })

    return JsonResponse({
        "items": items,
        "unreadCount": notifications.filter(
            read_at__isnull=True,
        ).count(),
        "page": page.number,
        "pageCount": page.paginator.num_pages,
        "csrfToken": get_token(request),
    })


@login_required
@require_POST
@csrf_protect
def notification_mark_read(request, notification_id):
    notifications = notifications_for(request.user)

    notification = get_object_or_404(
        notifications,
        pk=notification_id,
    )

    notifications.filter(
        pk=notification.pk,
        read_at__isnull=True,
    ).update(read_at=timezone.now())

    return JsonResponse({
        "success": True,
        "unreadCount": notifications.filter(
            read_at__isnull=True,
        ).count(),
    })