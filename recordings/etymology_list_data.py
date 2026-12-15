from .models import EtymologyPairWorkflow, SignbankEntry
from .services.signbank_service import SignbankService


from .services.paired_content_types import ETYMOLOGY, EXAMPLE_SENTENCE
from .models import PairedRecording


def paired_rows(content):
    """Eén query voor de twee rollen. Alleen echt aanwezige paren worden getoond."""
    examples = content == EXAMPLE_SENTENCE
# verwijderd stukje + waarom: dezelfde groepering wordt voor beide soorten paren gebruikt.
# def get_etymology_list_rows():

    service = SignbankService()

    with service.connection() as connection:
        # verwijderd stukje + waarom: de rol normaliseren zoals bij het opslaan.
        #                 LOWER(d.role) AS role,
        # verwijderd stukje + waarom: de rollen komen uit de typeconfiguratie.
        #             WHERE LOWER(d.role) IN ('ety', 'etymology_text')
        # verwijderd stukje + waarom: rollen als SQL-parameters doorgeven.
        #             """
        #         ).fetchall()
        notes = connection.execute(
            """
            SELECT
                d.id,
                d.gloss_id,
                d.count AS pair_number,
                LOWER(TRIM(d.role)) AS role,
                d.text,
                d.published,
                g.annotation_idgloss AS gloss
            FROM dictionary_definition d
            JOIN dictionary_gloss g ON g.id = d.gloss_id
            WHERE LOWER(TRIM(d.role)) IN (?, ?)
            ORDER BY g.annotation_idgloss, d.count, d.id
            """, (content.video_role, content.text_role)
        ).fetchall()

    # verwijderd stukje + waarom: voorbeeldzinnen delen geen statusrecords met etymologie.
    #     workflows = {
    workflows = {} if examples else {
        (workflow.signbank_entry.signbank_id, workflow.pair_number):
            workflow
        for workflow in (
            EtymologyPairWorkflow.objects
            .select_related("signbank_entry")
        )
    }

    queued = set()
    if examples:
        queued = set(PairedRecording.objects.filter(kind=content.key, pair_number__isnull=False)
                     .exclude(state=PairedRecording.State.APPROVED)
                     .values_list("signbank_id", "pair_number"))

    # verwijderd stukje + waarom: de lijst bevat vaak maar enkele gelinkte gebaren.
    #     local_ids = set(
    #         SignbankEntry.objects.values_list("signbank_id", flat=True)
    #     )
    # Geen volledige scan van alle Studio-gebaren bij een lege of korte lijst.
    ids = {note["gloss_id"] for note in notes}
    local_ids = set(SignbankEntry.objects.filter(signbank_id__in=ids).values_list(
        "signbank_id", flat=True)) if len(ids) <= 900 else set(
            SignbankEntry.objects.values_list("signbank_id", flat=True))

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

        # verwijderd stukje + waarom: de videorol verschilt per type.
        #         field = "videos" if note["role"] == "ety" else "texts"
        field = "videos" if note["role"] == content.video_role else "texts"

        group[field].append({
            "id": note["id"],
            "text": note["text"] or "",
        })

    result = []

    for key, group in groups.items():
        if examples and not any(item["text"].strip() for item in group["videos"] + group["texts"]):
            continue
        workflow = workflows.get(key)
        published = all(group.pop("publication_flags"))

        group["published"] = published
        group["workflow_id"] = workflow.pk if workflow else None

        # verwijderd stukje + waarom: de opnamestatus van voorbeeldzinnen komt uit de gedeelde werkvoorraad.
        #         if workflow:
        if key in queued:
            group["status"] = "QUEUED"
            group["status_label"] = "In opnamelijst"
        elif workflow:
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

        if examples:
            complete = not group["ambiguous"] and all(
                any(item["text"].strip() for item in group[field]) for field in ("videos", "texts"))
            group["published"] = complete and published
            if key not in queued and not group["published"]:
                group["status"] = "ADDED" if complete else ""
                group["status_label"] = "Pas toegevoegd" if complete else "Onvolledig"
        result.append(group)

    return result


def get_etymology_list_rows():
    return paired_rows(ETYMOLOGY)
