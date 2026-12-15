"""Gezamenlijke mail voor Studio-meldingen. Het standaardkanaal blijft apart."""
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse

logger = logging.getLogger(__name__)
ROUTES = {"voorbeeldzin": "signbank_examples", "etymologie": "signbank_etymology_list"}


def send_notification(kind, message, gloss, recipient):
    # Behoud de bestaande configuratienaam voor de geïnstalleerde containers.
    alias = "examples" if "examples" in settings.MAILERS else "default"
    link = settings.EXAMPLE_STUDIO_URL.rstrip("/") + reverse(ROUTES[kind]) + "?" + urlencode({"q": gloss})
    delivered = send_mail(f"VGT Studio · nieuw {kind}paar", message + "\n\n" + link,
                          settings.EXAMPLE_FROM, [recipient], using=alias)
    if settings.MAILERS[alias]["BACKEND"].endswith("console.EmailBackend"):
        return "Studio-melding aangemaakt. Testmail staat in de Docker-log. SMTP is nog niet ingesteld."
    return "" if delivered else "Studio-melding aangemaakt. De e-mail is niet verzonden."


def send_etymology_notification(recipient, gloss, number):
    # De afzonderlijke lokale testomgeving stuurt geen etymologiemails naar Sam.
    if settings.EXAMPLE_TEST_MODE:
        return
    try:
        warning = send_notification("etymologie", f"Nieuw etymologiepaar bij {gloss} (paar {number}).",
                                    gloss, recipient)
        if warning:
            logger.warning("%s", warning)
    except Exception:
        logger.exception("Etymologiemelding opgeslagen, e-mail niet bevestigd voor %s/%s", gloss, number)
