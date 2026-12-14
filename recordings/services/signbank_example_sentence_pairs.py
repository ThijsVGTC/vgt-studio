# verwijderd stukje + waarom: get_pairs en save_pair verwerken dezelfde rollen inclusief revisiecontrole.
# import logging
#
# from .signbank_service import SignbankService
# from .signbank_etymology import check_gloss_and_user, update_last_author
# from .example_sentence_video_storage import (
#     store_example_sentence_video,
#     discard_unused_example_sentence_video,
# )
#
# logger = logging.getLogger(__name__)
#
#
# VIDEO_ROLE = "vbzvideo"
# TEXT_ROLE = "vbzvertaling"
#
#
# def get_example_sentence_pairs(signbank_id):
#     if type(signbank_id) is not int or signbank_id <= 0:
#         raise ValueError("Ongeldig Signbank-ID.")
#
#     with SignbankService().connection() as conn:
#         gloss = conn.execute(
#             "SELECT id FROM dictionary_gloss WHERE id = ?",
#             (signbank_id,),
#         ).fetchone()
#
#         if gloss is None:
#             raise ValueError("Gebaar niet gevonden in Signbank.")
#
#         rows = conn.execute(
#             """
#             SELECT
#                 id,
#                 LOWER(TRIM(role)) AS role,
#                 text,
#                 count,
#                 published
#             FROM dictionary_definition
#             WHERE gloss_id = ?
#               AND LOWER(TRIM(role)) IN (?, ?)
#             ORDER BY count, id
#             """,
#             (signbank_id, VIDEO_ROLE, TEXT_ROLE),
#         ).fetchall()
#
#     groups = {}
#
#     for row in rows:
#         groups.setdefault(row["count"], []).append(dict(row))
#
#     pairs = []
#
#     for pair_number, notes in groups.items():
#         videos = [
#             note for note in notes
#             if note["role"] == VIDEO_ROLE
#         ]
#         texts = [
#             note for note in notes
#             if note["role"] == TEXT_ROLE
#         ]
#
#         ambiguous = (
#             type(pair_number) is not int
#             or pair_number < 0
#             or len(videos) > 1
#             or len(texts) > 1
#         )
#
#         complete = (
#             not ambiguous
#             and len(videos) == 1
#             and len(texts) == 1
#             and bool((videos[0]["text"] or "").strip())
#             and bool((texts[0]["text"] or "").strip())
#         )
#
#         pairs.append({
#             "signbankId": signbank_id,
#             "pairNumber": pair_number,
#             "videos": [
#                 {"id": note["id"], "text": note["text"] or ""}
#                 for note in videos
#             ],
#             "texts": [
#                 {"id": note["id"], "text": note["text"] or ""}
#                 for note in texts
#             ],
#             "complete": complete,
#             "ambiguous": ambiguous,
#             "published": (
#                 complete
#                 and all(note["published"] == 1 for note in notes)
#             ),
#         })
#
#     return pairs
#
# def create_example_sentence_pair(
#     signbank_id,
#     prepared_video_path,
#     text,
#     signbank_user_id,
#     published=False,
# ):
#     if type(signbank_id) is not int or signbank_id <= 0:
#         raise ValueError("Ongeldig Signbank-ID.")
#     if type(signbank_user_id) is not int or signbank_user_id <= 0:
#         raise ValueError("Ongeldige Signbank-gebruiker.")
#     if not isinstance(text, str) or not text.strip():
#         raise ValueError("Vul de Nederlandse vertaling in.")
#     if not prepared_video_path:
#         raise ValueError("Voeg een video-upload of cameraopname toe.")
#     if type(published) is not bool:
#         raise ValueError("Ongeldige publicatiestatus.")
#
#     text = text.strip()
#     stored = None
#
#     try:
#         with SignbankService().write_connection() as conn:
#             conn.execute("BEGIN IMMEDIATE")
#             check_gloss_and_user(conn, signbank_id, signbank_user_id)
#
#             gloss = conn.execute(
#                 "SELECT annotation_idgloss FROM dictionary_gloss WHERE id = ?",
#                 (signbank_id,),
#             ).fetchone()
#
#             existing = conn.execute(
#                 """
#                 SELECT DISTINCT count
#                 FROM dictionary_definition
#                 WHERE gloss_id = ? AND LOWER(TRIM(role)) IN (?, ?)
#                 """,
#                 (signbank_id, VIDEO_ROLE, TEXT_ROLE),
#             ).fetchall()
#
#             numbers = [row["count"] for row in existing]
#             if any(type(number) is not int or number < 0 for number in numbers):
#                 raise ValueError(
#                     "Controleer eerst de bestaande voorbeeldzinindices."
#                 )
#
#             pair_number = max(numbers, default=0) + 1
#             if pair_number > 2147483647:
#                 raise ValueError("Geen geldig paarnummer beschikbaar.")
#
#             stored = store_example_sentence_video(
#                 prepared_video_path=prepared_video_path,
#                 signbank_id=signbank_id,
#                 gloss=gloss["annotation_idgloss"] or "",
#                 pair_number=pair_number,
#             )
#
#             for role, value in (
#                 (VIDEO_ROLE, stored["url"]),
#                 (TEXT_ROLE, text),
#             ):
#                 conn.execute(
#                     """
#                     INSERT INTO dictionary_definition
#                         (gloss_id, role, text, count, published)
#                     VALUES (?, ?, ?, ?, ?)
#                     """,
#                     (
#                         signbank_id,
#                         role,
#                         value,
#                         pair_number,
#                         int(published),
#                     ),
#                 )
#
#             update_last_author(conn, signbank_id, signbank_user_id)
#
#     except Exception:
#         if stored is not None:
#             try:
#                 discard_unused_example_sentence_video(stored)
#             except Exception:
#                 logger.exception(
#                     "Opruimen van ongebruikte voorbeeldzinvideo mislukt."
#                 )
#         raise
#
#     return pair_number
