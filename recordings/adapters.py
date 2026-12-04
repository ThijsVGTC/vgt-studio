from django.contrib.auth import get_user_model
from allauth.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.http import HttpResponseForbidden

from .models import AllowedGoogleEmail


class VGTStudioSocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        email = (sociallogin.user.email or "").strip().lower()

        allowed = (
            bool(email)
            and AllowedGoogleEmail.objects.filter(
                email__iexact=email,
                active=True,
            ).exists()
        )

        if not allowed:
            raise ImmediateHttpResponse(
                HttpResponseForbidden(
                    "Dit e-mailadres heeft geen toegang tot VGT Studio."
                )
            )

        # Controleer bestaande Google-accounts ook eerst.
        if sociallogin.is_existing:
            return

        User = get_user_model()

        try:
            user = User.objects.get(email__iexact=email)

        except User.DoesNotExist:
            return

        except User.MultipleObjectsReturned:
            raise ImmediateHttpResponse(
                HttpResponseForbidden(
                    "Dit e-mailadres hoort bij meerdere Studio-accounts. "
                    "Neem contact op met de beheerder."
                )
            )

        sociallogin.connect(request, user)