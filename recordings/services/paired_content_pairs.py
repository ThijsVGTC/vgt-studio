import logging
from urllib.parse import urlsplit

from django.core.validators import URLValidator

from .paired_video_storage import PairedVideoStorage
from .signbank_etymology import (
    check_gloss_and_user,
    update_last_author,
)

logger = logging.getLogger(__name__)
import hashlib
import json

from .signbank_service import SignbankService


def read_notes(content_type, conn, signbank_id, pair_number=None):
    query = """
        SELECT id, LOWER(TRIM(role)) AS role, text, count, published
        FROM dictionary_definition
        WHERE gloss_id = ? AND LOWER(TRIM(role)) IN (?, ?)
    """
    parameters = [
        signbank_id,
        content_type.video_role.lower(),
        content_type.text_role.lower(),
    ]

    if pair_number is not None:
        query += " AND count = ?"
        parameters.append(pair_number)

    query += " ORDER BY count, id"

    return conn.execute(query, parameters).fetchall()


def pair_data(content_type, pair_number, rows, signbank_id=None):
    notes = [dict(row) for row in rows]

    videos = [
        {"id": note["id"], "text": note["text"] or ""}
        for note in notes
        if note["role"] == content_type.video_role.lower()
    ]
    texts = [
        {"id": note["id"], "text": note["text"] or ""}
        for note in notes
        if note["role"] == content_type.text_role.lower()
    ]

    ambiguous = (
        type(pair_number) is not int
        or pair_number < 0
        or len(videos) > 1
        or len(texts) > 1
    )

    has_video = (
        len(videos) == 1
        and bool(videos[0]["text"].strip())
    )
    has_text = (
        len(texts) == 1
        and bool(texts[0]["text"].strip())
    )

    complete = (
        not ambiguous
        and has_video
        and (has_text or not content_type.text_required)
    )

    published = (
        bool(notes)
        and all(bool(note["published"]) for note in notes)
    )

    if content_type.text_required:
        published = published and complete

    result = {
        "pairNumber": pair_number,
        "videos": videos,
        "texts": texts,
        "complete": complete,
        "ambiguous": ambiguous,
        "published": published,
        "revision": hashlib.sha256(
            json.dumps(
                notes,
                sort_keys=True,
                ensure_ascii=False,
            ).encode("utf-8")
        ).hexdigest(),
    }

    if signbank_id is not None:
        result["signbankId"] = signbank_id

    return result


def get_pairs(content_type, signbank_id):
    if type(signbank_id) is not int or signbank_id <= 0:
        raise ValueError("Ongeldig Signbank-ID.")

    with SignbankService().connection() as conn:
        gloss = conn.execute(
            "SELECT id FROM dictionary_gloss WHERE id = ?",
            (signbank_id,),
        ).fetchone()

        if gloss is None:
            raise ValueError("Gebaar niet gevonden in Signbank.")

        rows = read_notes(content_type, conn, signbank_id)

    groups = {}

    for row in rows:
        groups.setdefault(row["count"], []).append(row)

    return [
        pair_data(content_type, number, notes, signbank_id)
        for number, notes in groups.items()
    ]

def save_pair(
    content_type,
    signbank_id,
    text,
    signbank_user_id,
    video_url="",
    pair_number=None,
    expected_revision=None,
    prepared_video_path=None,
    keep_video=False,
    published=False,
):
    if type(signbank_id) is not int or signbank_id <= 0:
        raise ValueError("Ongeldig Signbank-ID.")

    if type(signbank_user_id) is not int or signbank_user_id <= 0:
        raise ValueError("Ongeldige Signbank-gebruiker.")

    if pair_number is not None and (
        type(pair_number) is not int
        or not 0 <= pair_number <= 2147483647
    ):
        raise ValueError("Ongeldig paarnummer.")

    if type(published) is not bool or type(keep_video) is not bool:
        raise ValueError(
            "Ongeldige keuze voor publicatie of videobron."
        )

    if text is not None and not isinstance(text, str):
        raise ValueError("Ongeldige tekst.")

    if video_url is not None and not isinstance(video_url, str):
        raise ValueError("Ongeldige videolink.")

    text = (text or "").strip()
    video_url = (video_url or "").strip()

    if content_type.text_required and not text:
        raise ValueError("Vul de Nederlandse vertaling in.")

    sources = sum([
        bool(video_url),
        prepared_video_path is not None,
        keep_video,
    ])

    if sources != 1:
        raise ValueError("Kies precies één videobron.")

    if keep_video and pair_number is None:
        raise ValueError(
            "Een nieuw paar heeft eerst een video nodig."
        )

    if video_url:
        if not content_type.allow_vimeo:
            raise ValueError(
                "Gebruik een video-upload of cameraopname, "
                "geen externe link."
            )

        URLValidator(schemes=["http", "https"])(video_url)
        parsed = urlsplit(video_url)

        if (
            parsed.hostname not in {
                "vimeo.com",
                "www.vimeo.com",
                "player.vimeo.com",
            }
            or parsed.username
            or parsed.password
        ):
            raise ValueError("Gebruik een geldige Vimeo-link.")

    storage = PairedVideoStorage(content_type)
    stored = None
    archived = None

    try:
        with SignbankService().write_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")

            check_gloss_and_user(
                conn,
                signbank_id,
                signbank_user_id,
            )

            if pair_number is None:
                numbers = [
                    row["count"]
                    for row in read_notes(
                        content_type, conn, signbank_id
                    )
                ]

                if any(
                    type(number) is not int or number < 0
                    for number in numbers
                ):
                    raise ValueError(
                        "Controleer eerst de bestaande paarindices."
                    )

                pair_number = max(numbers, default=0) + 1

                if pair_number > 2147483647:
                    raise ValueError(
                        "Geen geldig paarnummer beschikbaar."
                    )

                existing = []

            else:
                existing = read_notes(
                    content_type,
                    conn,
                    signbank_id,
                    pair_number,
                )

                if not existing:
                    raise ValueError(
                        "Dit paar bestaat niet meer. "
                        "Laad de gegevens opnieuw."
                    )

                current = pair_data(
                    content_type, pair_number, existing
                )

                if current["ambiguous"]:
                    raise ValueError(
                        "De koppeling van dit paar moet "
                        "eerst worden nagekeken."
                    )

                if expected_revision != current["revision"]:
                    raise ValueError(
                        "Dit paar is ondertussen gewijzigd. "
                        "Laad de gegevens opnieuw."
                    )

            previous_by_role = {
                row["role"]: row for row in existing
            }

            previous_video = previous_by_role.get(
                content_type.video_role.lower()
            )

            previous_url = (
                (previous_video["text"] or "").strip()
                if previous_video else ""
            )

            if keep_video:
                video_url = previous_url

                if not video_url:
                    raise ValueError(
                        "Dit paar heeft nog geen video."
                    )

                if not content_type.allow_vimeo:
                    base = urlsplit(storage.base_url)
                    parsed = urlsplit(video_url)

                    if (
                        parsed.scheme != base.scheme
                        or parsed.netloc != base.netloc
                        or not parsed.path.startswith(base.path)
                    ):
                        raise ValueError(
                            "Deze video hoort niet bij "
                            "de eigen video-opslag."
                        )

            elif prepared_video_path is not None:
                gloss = conn.execute(
                    """
                    SELECT annotation_idgloss
                    FROM dictionary_gloss
                    WHERE id = ?
                    """,
                    (signbank_id,),
                ).fetchone()

                stored = storage.store(
                    prepared_video_path,
                    signbank_id,
                    gloss["annotation_idgloss"] or "",
                    pair_number,
                )

                video_url = stored["url"]

            if (
                not keep_video
                and previous_url
                and previous_url != video_url
            ):
                archived = storage.archive(previous_url)

            for role, value in (
                (content_type.video_role, video_url),
                (content_type.text_role, text),
            ):
                previous = previous_by_role.get(role.lower())

                if previous is None:
                    conn.execute(
                        """
                        INSERT INTO dictionary_definition
                            (gloss_id, role, text, count, published)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            signbank_id,
                            role,
                            value,
                            pair_number,
                            int(published),
                        ),
                    )

                else:
                    conn.execute(
                        """
                        UPDATE dictionary_definition
                        SET text = ?, published = ?
                        WHERE id = ?
                          AND gloss_id = ?
                          AND count = ?
                          AND LOWER(TRIM(role)) = ?
                        """,
                        (
                            value,
                            int(published),
                            previous["id"],
                            signbank_id,
                            pair_number,
                            role.lower(),
                        ),
                    )

            update_last_author(
                conn,
                signbank_id,
                signbank_user_id,
            )

            saved = pair_data(
                content_type,
                pair_number,
                read_notes(
                    content_type,
                    conn,
                    signbank_id,
                    pair_number,
                ),
                signbank_id,
            )

            if not saved["complete"]:
                raise ValueError(
                    "Het paar is niet volledig opgeslagen."
                )

    except Exception:
        if stored is not None:
            try:
                storage.discard_unused(stored)
            except Exception:
                logger.exception(
                    "Opruimen van een ongebruikte video mislukt."
                )
        raise

    if archived is not None:
        try:
            storage.discard_archived(archived)
        except Exception:
            logger.exception(
                "Paar opgeslagen en oude video gearchiveerd; "
                "opruimen nog niet afgerond."
            )

    return saved

# verwijderd stukje + waarom: geen actieve route verwijdert een paar. Behouden voor een latere uitbreiding.
# def delete_pair(
#     content_type,
#     signbank_id,
#     pair_number,
#     expected_revision,
#     signbank_user_id,
# ):
#     if type(signbank_id) is not int or signbank_id <= 0:
#         raise ValueError("Ongeldig Signbank-ID.")
#
#     if (
#         type(pair_number) is not int
#         or not 0 <= pair_number <= 2147483647
#     ):
#         raise ValueError("Ongeldig paarnummer.")
#
#     storage = PairedVideoStorage(content_type)
#     archived = None
#
#     with SignbankService().write_connection() as conn:
#         conn.execute("BEGIN IMMEDIATE")
#
#         check_gloss_and_user(
#             conn,
#             signbank_id,
#             signbank_user_id,
#         )
#
#         rows = read_notes(
#             content_type,
#             conn,
#             signbank_id,
#             pair_number,
#         )
#
#         if not rows:
#             raise ValueError(
#                 "Dit paar bestaat niet meer. "
#                 "Laad de gegevens opnieuw."
#             )
#
#         current = pair_data(content_type, pair_number, rows)
#
#         if current["ambiguous"]:
#             raise ValueError(
#                 "De koppeling van dit paar moet "
#                 "eerst worden nagekeken."
#             )
#
#         if expected_revision != current["revision"]:
#             raise ValueError(
#                 "Dit paar is ondertussen gewijzigd. "
#                 "Laad de gegevens opnieuw."
#             )
#
#         if current["videos"]:
#             video_url = current["videos"][0]["text"].strip()
#
#             if video_url:
#                 archived = storage.archive(video_url)
#
#         conn.execute(
#             """
#             DELETE FROM dictionary_definition
#             WHERE gloss_id = ?
#               AND count = ?
#               AND LOWER(TRIM(role)) IN (?, ?)
#             """,
#             (
#                 signbank_id,
#                 pair_number,
#                 content_type.video_role.lower(),
#                 content_type.text_role.lower(),
#             ),
#         )
#
#         update_last_author(
#             conn,
#             signbank_id,
#             signbank_user_id,
#         )
#
#     if archived is not None:
#         try:
#             storage.discard_archived(archived)
#         except Exception:
#             logger.exception(
#                 "Paar verwijderd en video gearchiveerd; "
#                 "opruimen nog niet afgerond."
#             )
