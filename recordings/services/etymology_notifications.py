import fcntl
import os
from pathlib import Path

from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from recordings.models import (
    EtymologyNotificationScanState,
    EtymologyPairSeen,
    SignbankEntry,
    StudioNotification,
)
from .notification_mail import send_etymology_notification
from functools import partial
from .signbank_service import SignbankService


def scan_etymology_notifications(recipient_email):
    recipient_email = recipient_email.strip().lower()
    validate_email(recipient_email)

    lock_path = Path(
        os.environ.get(
            "ETYMOLOGY_NOTIFICATION_LOCK_PATH",
            "/app/sync_locks/etymology_notifications.lock",
        )
    )
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    with lock_path.open("a+") as lock:
        try:
            fcntl.flock(
                lock,
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            return {"skipped": True}

        return _scan(recipient_email)


def _scan(recipient_email):
    service = SignbankService()

    with service.connection() as connection:
        pairs = connection.execute(
            """
            SELECT
                d.gloss_id AS signbank_id,
                d.count AS pair_number,
                g.annotation_idgloss AS gloss
            FROM dictionary_definition d
            JOIN dictionary_gloss g ON g.id = d.gloss_id
            WHERE LOWER(d.role) IN ('ety', 'etymology_text')
              AND typeof(d.count) = 'integer'
              AND d.count >= 0
            GROUP BY
                d.gloss_id,
                d.count,
                g.annotation_idgloss
            ORDER BY d.gloss_id, d.count
            """
        ).fetchall()

    entry_ids = dict(
        SignbankEntry.objects.values_list("signbank_id", "pk")
    )

    notification_count = 0
    new_pair_count = 0

    with transaction.atomic():
        state, _ = (
            EtymologyNotificationScanState.objects.get_or_create(
                key="default"
            )
        )

        state = (
            EtymologyNotificationScanState.objects
            .select_for_update()
            .get(pk=state.pk)
        )

        baseline = state.initialized_at is None

        for pair in pairs:
            signbank_id = pair["signbank_id"]
            pair_number = pair["pair_number"]
            gloss = pair["gloss"] or str(signbank_id)

            _, created = EtymologyPairSeen.objects.get_or_create(
                signbank_id=signbank_id,
                pair_number=pair_number,
            )

            if not created:
                continue

            new_pair_count += 1

            # De eerste scan registreert alleen bestaande paren.
            if baseline:
                continue

            _, notification_created = (
                StudioNotification.objects.get_or_create(
                    recipient_email=recipient_email,
                    event_key=(
                        f"etymology-pair-added:"
                        f"{signbank_id}:{pair_number}"
                    ),
                    defaults={
                        "signbank_entry_id": entry_ids.get(signbank_id),
                        "gloss": gloss,
                        "pair_number": pair_number,
                        "message": (
                            "Nieuw etymologiepaar toegevoegd voor "
                            f"{gloss}."
                        ),
                    },
                )
            )

            if notification_created:
                # Alleen een nieuw, definitief opgeslagen bericht krijgt een mail.
                transaction.on_commit(partial(send_etymology_notification, recipient_email, gloss, pair_number))
                notification_count += 1

        now = timezone.now()

        if baseline:
            state.initialized_at = now

        state.last_scanned_at = now
        state.save(update_fields=[
            "initialized_at",
            "last_scanned_at",
        ])

    return {
        "skipped": False,
        "baseline": baseline,
        "total_pairs": len(pairs),
        "new_pairs": new_pair_count,
        "notifications": notification_count,
    }