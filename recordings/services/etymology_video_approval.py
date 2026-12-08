import logging
from pathlib import Path

from django.db import connection
from django.utils import timezone

from recordings.models import EtymologyVideoAttempt
from .signbank_service import SignbankService
from .signbank_etymology import check_gloss_and_user, update_last_author
from .signbank_etymology_pairs import _read_notes, _pair_data
from .etymology_video_storage import (
    store_etymology_video,
    archive_etymology_video,
    discard_unused_etymology_video,
    discard_archived_etymology_video,
)

logger = logging.getLogger(__name__)


class EtymologyApprovalConflict(ValueError):
    """De vervanging is gestopt voordat Signbank werd bijgewerkt."""


def replace_reviewed_etymology_video(attempt, signbank_user_id):
    if connection.in_atomic_block:
        raise RuntimeError(
            "Rond de Studio-transactie af voordat Signbank wordt bijgewerkt."
        )

    if (
        attempt.review_status != EtymologyVideoAttempt.ReviewStatus.PROCESSING
        or attempt.review_started_at is None
    ):
        raise EtymologyApprovalConflict("Deze goedkeuring is niet gestart.")

    pair_number = attempt.target_pair_number

    if type(pair_number) is not int or pair_number < 0:
        raise EtymologyApprovalConflict("Ongeldig etymologiepaarnummer.")

    if not attempt.video:
        raise EtymologyApprovalConflict("De geüploade video ontbreekt.")

    video_path = Path(attempt.video.path)

    if (
        not video_path.is_file()
        or video_path.suffix.lower() != ".mp4"
        or video_path.stat().st_size == 0
    ):
        raise EtymologyApprovalConflict(
            "De geüploade MP4 ontbreekt of is leeg."
        )

    stored = None
    archived = None
    previous_url = ""
    archive_path = ""

    try:
        with SignbankService().write_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")

            try:
                check_gloss_and_user(
                    conn,
                    attempt.target_signbank_id,
                    signbank_user_id,
                )

                rows = _read_notes(
                    conn,
                    attempt.target_signbank_id,
                    pair_number,
                )

                pair = _pair_data(pair_number, rows)

                if not rows or pair["ambiguous"]:
                    raise ValueError(
                        "Het etymologiepaar ontbreekt of is niet eenduidig."
                    )

                if pair["revision"] != attempt.expected_pair_revision:
                    raise ValueError(
                        "Het paar is sinds de opname gewijzigd. "
                        "Vernieuw de gegevens voordat je verdergaat."
                    )

                gloss = conn.execute(
                    """
                    SELECT annotation_idgloss
                    FROM dictionary_gloss
                    WHERE id = ?
                    """,
                    (attempt.target_signbank_id,),
                ).fetchone()

                stored = store_etymology_video(
                    prepared_video_path=video_path,
                    signbank_id=attempt.target_signbank_id,
                    gloss=gloss["annotation_idgloss"] or "",
                    pair_number=pair_number,
                )

                old_video = next(
                    (row for row in rows if row["role"] == "ety"),
                    None,
                )

                previous_url = (
                    (old_video["text"] or "")
                    if old_video is not None
                    else ""
                )

                archived = archive_etymology_video(previous_url)

                archive_path = (
                    str(archived["archive_path"])
                    if archived
                    else ""
                )

                # Bewaar herstelgegevens vóór de wijziging in Signbank.
                saved = EtymologyVideoAttempt.objects.filter(
                    pk=attempt.pk,
                    review_status=(
                        EtymologyVideoAttempt.ReviewStatus.PROCESSING
                    ),
                    review_started_at=attempt.review_started_at,
                    replacement_video_url="",
                    recording_id=attempt.recording_id,
                    recording__status="REVIEW",
                    recording__workflow__pair_number=pair_number,
                    recording__workflow__signbank_entry__signbank_id=(
                        attempt.target_signbank_id
                    ),
                ).update(
                    previous_video_url=previous_url,
                    replacement_video_url=stored["url"],
                    archived_video_path=archive_path,
                    updated_at=timezone.now(),
                )

                if saved != 1:
                    raise ValueError(
                        "De opname is ondertussen gewijzigd "
                        "of wordt al verwerkt."
                    )

                if old_video is None:
                    conn.execute(
                        """
                        INSERT INTO dictionary_definition
                            (gloss_id, role, text, count, published)
                        VALUES (?, 'ety', ?, ?, ?)
                        """,
                        (
                            attempt.target_signbank_id,
                            stored["url"],
                            pair_number,
                            int(pair["published"]),
                        ),
                    )

                else:
                    # Alleen de videolink aanpassen.
                    conn.execute(
                        """
                        UPDATE dictionary_definition
                        SET text = ?
                        WHERE id = ?
                          AND gloss_id = ?
                          AND LOWER(role) = 'ety'
                          AND count = ?
                        """,
                        (
                            stored["url"],
                            old_video["id"],
                            attempt.target_signbank_id,
                            pair_number,
                        ),
                    )

                update_last_author(
                    conn,
                    attempt.target_signbank_id,
                    signbank_user_id,
                )

            except ValueError as exc:
                raise EtymologyApprovalConflict(str(exc)) from exc

    except Exception:
        if stored is not None:
            try:
                discard_unused_etymology_video(stored)

            except Exception:
                logger.exception(
                    "Nieuwe etymologievideo behouden: "
                    "opslaguitkomst onbekend."
                )

        raise

    if archived is not None:
        try:
            discard_archived_etymology_video(archived)

        except Exception:
            logger.exception(
                "Video vervangen; opruimen van de oude video "
                "niet afgerond."
            )

    return {
        "video_url": stored["url"],
        "previous_video_url": previous_url,
        "archived_video_path": archive_path,
    }