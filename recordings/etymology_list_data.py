from .models import EtymologyPairWorkflow, SignbankEntry
from .services.signbank_service import SignbankService


def get_etymology_list_rows():
    service = SignbankService()

    with service.connection() as connection:
        notes = connection.execute(
            """
            SELECT
                d.id,
                d.gloss_id,
                d.count AS pair_number,
                LOWER(d.role) AS role,
                d.text,
                d.published,
                g.annotation_idgloss AS gloss
            FROM dictionary_definition d
            JOIN dictionary_gloss g ON g.id = d.gloss_id
            WHERE LOWER(d.role) IN ('ety', 'etymology_text')
            ORDER BY g.annotation_idgloss, d.count, d.id
            """
        ).fetchall()

    workflows = {
        (workflow.signbank_entry.signbank_id, workflow.pair_number):
            workflow
        for workflow in (
            EtymologyPairWorkflow.objects
            .select_related("signbank_entry")
        )
    }

    local_ids = set(
        SignbankEntry.objects.values_list("signbank_id", flat=True)
    )

    groups = {}

    for note in notes:
        key = (note["gloss_id"], note["pair_number"])

        if key not in groups:
            groups[key] = {
                "signbank_id": note["gloss_id"],
                "gloss": note["gloss"] or "",
                "pair_number": note["pair_number"],
                "videos": [],
                "texts": [],
                "publication_flags": [],
                "can_open_gloss": note["gloss_id"] in local_ids,
            }

        group = groups[key]
        group["publication_flags"].append(bool(note["published"]))

        field = "videos" if note["role"] == "ety" else "texts"

        group[field].append({
            "id": note["id"],
            "text": note["text"] or "",
        })

    result = []

    for key, group in groups.items():
        workflow = workflows.get(key)
        published = all(group.pop("publication_flags"))

        group["published"] = published
        group["workflow_id"] = workflow.pk if workflow else None

        if workflow:
            group["status"] = workflow.status
            group["status_label"] = workflow.get_status_display()
        elif published:
            group["status"] = EtymologyPairWorkflow.Status.PUBLISHED
            group["status_label"] = "Op woordenboek"
        else:
            group["status"] = ""
            group["status_label"] = "Nog niet ingedeeld"

        group["ambiguous"] = (
            type(group["pair_number"]) is not int
            or group["pair_number"] < 0
            or len(group["videos"]) > 1
            or len(group["texts"]) > 1
        )

        result.append(group)

    return result