"""Een melding per nieuw paar, ook als het later opnieuw wordt opgenomen."""
import logging
# verwijderd stukje + waarom: verplaatst naar notification_mail.py.
# from urllib.parse import urlencode


from django.conf import settings
# verwijderd stukje + waarom: verplaatst naar notification_mail.py.
# from django.core.mail import send_mail

from django.core.validators import validate_email
# verwijderd stukje + waarom: verplaatst naar notification_mail.py.
# from django.urls import reverse


from .notification_mail import send_notification
from ..models import SignbankEntry, StudioNotification

logger = logging.getLogger(__name__)


def notify_new(signbank_id, gloss, number):
    try:
        recipient = settings.EXAMPLE_RECIPIENT.strip().lower()
        validate_email(recipient)
        message = f"Nieuw voorbeeldzinpaar bij {gloss} (paar {number})."
        _, created = StudioNotification.objects.get_or_create(
            recipient_email=recipient, event_key=f"example:{signbank_id}:{number}",
            defaults=dict(signbank_entry=SignbankEntry.objects.filter(signbank_id=signbank_id).first(),
                          message=message, gloss=gloss, pair_number=number))
        if not created:
            return ""
        # verwijderd stukje + waarom: dezelfde afzender en mailserver gebruiken voor beide soorten.
        #         link = settings.EXAMPLE_STUDIO_URL.rstrip("/") + reverse("signbank_examples") + "?" + urlencode({"q": gloss})
        #         alias = "examples" if "examples" in settings.MAILERS else "default"
        #         delivered = send_mail("VGT Studio · nieuw voorbeeldzinpaar", message + "\n\n" + link,
        #                               settings.EXAMPLE_FROM, [recipient], using=alias)
        #         if settings.MAILERS[alias]["BACKEND"].endswith("console.EmailBackend"):
        #             return "Studio-melding aangemaakt. Testmail staat in de Docker-log. SMTP is nog niet ingesteld."
        #         if not delivered:
        #             return "Studio-melding aangemaakt. De e-mail is niet verzonden."
        return send_notification("voorbeeldzin", message, gloss, recipient)
    except Exception:
        logger.exception("Controleer melding en mail voor voorbeeldzin %s/%s", signbank_id, number)
        return "Paar opgeslagen. Controleer de melding en e-mailinstellingen."
    return ""
