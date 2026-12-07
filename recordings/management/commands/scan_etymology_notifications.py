import os

from django.core.management.base import BaseCommand

from recordings.services.etymology_notifications import (
    scan_etymology_notifications,
)


class Command(BaseCommand):
    help = "Herken nieuwe etymologieparen en maak meldingen aan."

    def handle(self, *args, **options):
        recipient = os.environ.get(
            "ETYMOLOGY_NOTIFICATION_RECIPIENT",
            "sam.vertraete@vgtc.be",
        ).strip().lower()

        result = scan_etymology_notifications(recipient)

        if result["skipped"]:
            self.stdout.write(
                "Er loopt al een scan. Deze uitvoering is overgeslagen."
            )
            return

        if result["baseline"]:
            self.stdout.write(self.style.SUCCESS(
                f"Eerste registratie voltooid: "
                f"{result['total_pairs']} bestaande paren. "
                "Er zijn geen meldingen aangemaakt."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"{result['new_pairs']} nieuwe paren gevonden. "
                f"{result['notifications']} meldingen aangemaakt "
                f"voor {recipient}."
            ))