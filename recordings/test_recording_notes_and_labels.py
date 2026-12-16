import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from gebarometer.models import GebarometerItem

from .models import (
    RECORDING_LIST_LABEL, AllowedGoogleEmail, EtymologyPairWorkflow, EtymologyRecording,
    EtymologyVideoAttempt, PairedAttempt, RecordingItem, SignbankEntry,
)
from .paired_views import workflow


class RecordingNotesAndLabelsTests(TestCase):
    def setUp(self):
        email = "studio@example.org"
        AllowedGoogleEmail.objects.create(email=email)
        self.user = get_user_model().objects.create_user("studio", email=email, is_staff=True)
        self.client.force_login(self.user)
        self.entry = SignbankEntry.objects.create(
            signbank_id=42,
            gloss="TEST",
            labels="expliciet",
            opmerkingen=[{"id": 1, "type": "note", "text": "Oude gesynchroniseerde opmerking."}],
        )
        self.media = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=Path(self.media)))
        self.signbank_db = Path(self.media) / "signbank.db"
        self.enterContext(patch.dict(os.environ, SIGNBANK_DB_PATH=str(self.signbank_db)))
        with sqlite3.connect(self.signbank_db) as connection:
            connection.executescript("""
                CREATE TABLE dictionary_definition (id INTEGER, gloss_id INTEGER, role TEXT, text TEXT);
                INSERT INTO dictionary_definition VALUES
                    (1, 42, 'note', 'Opmerking uit Signbank.'),
                    (2, 42, 'etymology_text', 'Tekst bij een etymologiepaar.'),
                    (3, 43, 'note', 'Opmerking bij een ander gebaar.');
            """)

    def signbank_rows(self, **filters):
        response = self.client.get(reverse("signbank_list"), {"format": "json", **filters})
        return response.json()["rows"]

    def add_recording(self):
        response = self.client.post(
            reverse("signbank_add_to_recordings"), {"signbank_ids": [self.entry.signbank_id]}
        )
        self.assertTrue(response.json()["success"])
        return RecordingItem.objects.get(signbank_id=self.entry.signbank_id)

    def test_internal_label_follows_review_and_replanning(self):
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [])
        item = self.add_recording()
        self.assertEqual(self.signbank_rows(internal_label=RECORDING_LIST_LABEL)[0]["internalLabels"],
                         [RECORDING_LIST_LABEL])
        self.assertEqual(self.signbank_rows(internal_label="__geen_label__"), [])
        self.assertEqual(self.signbank_rows(
            internal_mode="exclude", hidden_internal_label=RECORDING_LIST_LABEL
        ), [])

        item.new_video = SimpleUploadedFile("test.mp4", b"fixture")
        item.new_video_status = "WACHT_OP_CONTROLE"
        item.review_status = "OPGENOMEN"
        item.save()
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [RECORDING_LIST_LABEL])

        review_url = reverse("gloss_review_data")
        pending, = self.client.get(review_url).json()["rows"]
        response = self.client.post(pending["rejectUrl"], {
            "expected_updated_at": pending["updatedAt"], "remarks": "Opnieuw filmen.",
        })
        self.assertTrue(response.json()["ok"])
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [RECORDING_LIST_LABEL])

        rejected, = self.client.get(review_url, {"status": "REJECTED"}).json()["rows"]
        response = self.client.post(rejected["reopenUrl"], {
            "expected_updated_at": rejected["updatedAt"],
        })
        self.assertTrue(response.json()["ok"])
        pending, = self.client.get(review_url).json()["rows"]
        response = self.client.post(pending["approveUrl"], {
            "expected_updated_at": pending["updatedAt"],
        })
        self.assertTrue(response.json()["ok"])
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [])

        item = self.add_recording()
        self.assertEqual(item.new_video_status, "GOEDGEKEURD")
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [RECORDING_LIST_LABEL])

        item.removed_from_list = True
        item.save(update_fields=["removed_from_list"])
        self.assertEqual(self.signbank_rows()[0]["internalLabels"], [])

    def test_recording_comments_visible_with_and_without_series(self):
        item = self.add_recording()
        item.remarks = "Opmerking bij de opname."
        item.video_review_remarks = "Opmerking bij de controle."
        item.save()
        GebarometerItem.objects.create(
            signbank_entry=self.entry,
            remarks="Algemene opmerking uit de Gebarometer.",
            internal_remarks="Interne opmerking uit de Gebarometer.",
        )
        url = reverse("recording_detail", args=[self.entry.signbank_id])

        for in_series in (False, True):
            with self.subTest(in_series=in_series):
                session = self.client.session
                session["opnamereeks_actief"] = in_series
                session["recording_series"] = [self.entry.signbank_id]
                session.save()
                response = self.client.get(url)
                self.assertNotContains(response, "Oude gesynchroniseerde opmerking.")
                self.assertNotContains(response, "Tekst bij een etymologiepaar.")
                self.assertNotContains(response, "Opmerking bij een ander gebaar.")
                for remark in (
                    "Opmerking uit Signbank.",
                    item.remarks,
                    item.video_review_remarks,
                    "Algemene opmerking uit de Gebarometer.",
                    "Interne opmerking uit de Gebarometer.",
                ):
                    self.assertContains(response, remark)

    def test_recording_uses_synced_notes_when_signbank_cannot_be_read(self):
        item = self.add_recording()
        self.signbank_db.unlink()
        with self.assertLogs("recordings.recording_notes", level="WARNING"):
            response = self.client.get(reverse("recording_detail", args=[item.signbank_id]))
        self.assertContains(response, "Oude gesynchroniseerde opmerking.")

    def test_example_recording_returns_review_history_and_signbank_notes(self):
        item = workflow.jobs.create(
            kind=workflow.content.key, signbank_id=self.entry.signbank_id,
            gloss=self.entry.gloss, text="Mijn zin.", created_by=self.user.pk,
            remarks="Opnameopmerking.",
        )
        for remark in ("Eerste beoordeling.", "Tweede beoordeling."):
            PairedAttempt.objects.create(job=item, status="REJECTED", remarks=remark)
        response = self.client.get(reverse("example_screen_data", args=[item.pk])).json()
        self.assertEqual(response["recording"]["remarks"], "Opnameopmerking.")
        self.assertEqual([attempt["remarks"] for attempt in response["attempts"]],
                         ["Eerste beoordeling.", "Tweede beoordeling."])
        self.assertEqual(response["relatedComments"][0]["text"], "Opmerking uit Signbank.")

    @patch("recordings.etymology_recording_screen_views.get_etymology_pairs", return_value=[])
    def test_etymology_recording_returns_review_and_signbank_notes(self, get_pairs):
        pair = EtymologyPairWorkflow.objects.create(signbank_entry=self.entry, pair_number=1)
        item = EtymologyRecording.objects.create(workflow=pair, remarks="Opnameopmerking.")
        EtymologyVideoAttempt.objects.create(
            recording=item, source_type="UPLOAD", target_signbank_id=self.entry.signbank_id,
            review_status="REJECTED", review_remarks="Controleopmerking.",
        )
        response = self.client.get(reverse("etymology_recording_screen_data", args=[item.pk])).json()
        self.assertEqual(response["recording"]["remarks"], "Opnameopmerking.")
        self.assertEqual(response["attempts"][0]["remarks"], "Controleopmerking.")
        self.assertEqual(response["relatedComments"][0]["text"], "Opmerking uit Signbank.")
