import logging
import sqlite3

from .services.signbank_service import SignbankService, read_signbank_notes


logger = logging.getLogger(__name__)


def recording_notes(recording_items):
    recording_comments = []

    for item in recording_items:

        if item.remarks and item.remarks.strip():
            recording_comments.append({
                "source": "Opnames",
                "text": item.remarks.strip(),
                "author": item.recording_by or "",
                "recording_id": item.id,
            })

        if item.video_review_remarks and item.video_review_remarks.strip():
            recording_comments.append({
                "source": "Videocontrole",
                "text": item.video_review_remarks.strip(),
                "author": "",
                "recording_id": item.id,
            })
    return recording_comments


def gebarometer_notes(entry):
    gebarometer_comments = []
    for item in entry.gebarometer_items.all():

        if item.remarks and item.remarks.strip():
            gebarometer_comments.append({
                "source": "Gebarometer",
                "type": "Algemene opmerking",
                "text": item.remarks.strip(),
                "author": "",
                "date": item.updated_at,
                "item_id": item.id,
            })

        if item.internal_remarks and item.internal_remarks.strip():
            gebarometer_comments.append({
                "source": "Gebarometer",
                "type": "Interne opmerking",
                "text": item.internal_remarks.strip(),
                "author": "",
                "date": item.updated_at,
                "item_id": item.id,
            })

    return gebarometer_comments


def signbank_notes(opmerkingen):
    signbank_comments = []
    etymology_texts = []

    for opmerking in opmerkingen or []:
        text = (opmerking.get("text") or "").strip()
        role = (
            opmerking.get("type")
            or opmerking.get("role")
            or ""
        ).strip()

        if not text:
            continue

        if role.lower() == "etymology_text":
            etymology_texts.append({
                "id": opmerking.get("id"),
                "text": text,
            })
            continue

        signbank_comments.append({
            "id": opmerking.get("id"),
            "source": "Signbank",
            "text": text,
            "author": role,
            "date": None,
        })
    return signbank_comments, etymology_texts


def related_recording_notes(signbank_id, entry):
    """Toon actuele Signbank-opmerkingen, ook tussen twee synchronisaties."""
    try:
        with SignbankService().connection() as connection:
            opmerkingen = read_signbank_notes(connection, signbank_id)
    except sqlite3.Error:
        logger.warning("Signbank-opmerkingen voor %s uit de Studio-kopie gelezen", signbank_id)
        opmerkingen = entry.opmerkingen if entry else []
    notes, _ = signbank_notes(opmerkingen)
    return notes + (gebarometer_notes(entry) if entry else [])
