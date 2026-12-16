from urllib.parse import urlencode

from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse

from .models import AllowedGoogleEmail


class LoginRequiredMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        public_paths = (
            "/accounts/",
            "/logged-out/",
            "/admin/",
            "/signbank/cron-sync/",
        )

        # Deze routes behouden hun eigen toegangscontrole.
        # Aanmelden en uitloggen moeten bereikbaar blijven.
        if request.path.startswith(public_paths):
            return self.get_response(request)

        if request.path == "/api/capture/v1/series/" or (
            request.path.startswith("/api/capture/v1/items/") and request.path.endswith("/video/")
        ):
            return self.get_response(request)

        if not request.user.is_authenticated:
            login_url = reverse("account_login")
            query = urlencode({
                "next": request.get_full_path(),
            })

            return redirect(f"{login_url}?{query}")

        email = (request.user.email or "").strip().lower()

        allowed = (
            request.user.is_active
            and bool(email)
            and AllowedGoogleEmail.objects.filter(
                email__iexact=email,
                active=True,
            ).exists()
        )

        if not allowed:
            return HttpResponseForbidden(
                "Dit e-mailadres heeft geen toegang tot VGT Studio. "
                "Neem contact op met de beheerder."
            )

        return self.get_response(request)