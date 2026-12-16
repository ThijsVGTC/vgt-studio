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


def signbank_notes(entry):
    signbank_comments = []
    etymology_texts = []

    for opmerking in entry.opmerkingen or []:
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


def related_recording_notes(entry):
    """De opmerkingen bij het gebaar dat bij deze opname hoort."""
    if entry is None:
        return []
    notes, _ = signbank_notes(entry)
    return notes + gebarometer_notes(entry)
