"""Geïsoleerde integratietests. Nooit de echte Signbank of videomap gebruiken."""
import os
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import nullcontext

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import PairedRecording, SignbankEntry
from .paired_views import workflow


class PairedTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        db = root / "test.db"
        self.enterContext(patch.dict(os.environ, SIGNBANK_DB_PATH=str(db)))
        self.enterContext(self.settings(BASE_DIR=root, SIGNBANK_EXAMPLESENTENCEVIDEO_ROOT=root / "videos",
                                        SIGNBANK_EXAMPLESENTENCE_ARCHIVE_ROOT=root / "archive"))
        with sqlite3.connect(db) as conn:
            conn.executescript("""
                CREATE TABLE dictionary_gloss(id INTEGER, annotation_idgloss TEXT, lastUpdated TEXT);
                CREATE TABLE auth_user(id INTEGER, is_active INTEGER);
                CREATE TABLE dictionary_gloss_lastUpdater(gloss_id INTEGER, user_id INTEGER);
                CREATE TABLE dictionary_definition(id INTEGER PRIMARY KEY, gloss_id INTEGER, role TEXT,
                                                   text TEXT, count INTEGER, published INTEGER);
                INSERT INTO dictionary_gloss VALUES(42, 'TEST', NULL);
                INSERT INTO auth_user VALUES(5, 1);
            """)
        SignbankEntry.objects.create(signbank_id=42, gloss="TEST")
        from .models import AllowedGoogleEmail
        AllowedGoogleEmail.objects.create(email="test@example.org")
        self.user = get_user_model().objects.create_user(username="tester", email="test@example.org", is_staff=True)
        self.client.force_login(self.user)
        self.url = reverse("paired_action")
        video = root / "prepared.mp4"
        video.write_bytes(b"fixture")
        self.enterContext(patch("recordings.paired_views.prepare_signbank_video", side_effect=lambda f: nullcontext(video)))
        self.enterContext(patch("recordings.paired_views.get_signbank_identity", return_value=SimpleNamespace(signbank_id=5)))
        self.enterContext(patch("recordings.paired_views.call_command"))

    def post(self, action, status=200, **values):
        result = self.client.post(self.url, dict(action=action, **values))
        self.assertEqual(result.status_code, status, result.content[:300])
        return result.json()

    def submit(self, pk, version):
        self.post("submit", id=pk, version=version, source_type="webcam", text="Mijn zin.",
                  video=SimpleUploadedFile("test.webm", b"fixture"))

    def pairs(self):
        return self.client.get(reverse("paired_detail", args=[42])).json()["pairs"]

    def test_roundtrip(self):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        self.assertEqual(self.pairs(), [])
        self.post("reject", 400, id=pk, version=2, remarks=" ")
        self.post("reject", id=pk, version=2, remarks="Herneem.")
        self.assertEqual(workflow.jobs.get().remarks, "Herneem.")
        self.submit(pk, 3)
        self.post("approve", id=pk, version=4)
        self.post("approve", 409, id=pk, version=4)
        pair, = self.pairs()
        self.assertTrue(pair["complete"])
        self.assertFalse(pair["published"])
        self.assertEqual(pair["texts"][0]["text"], "Mijn zin.")
        self.assertEqual(workflow.jobs.get().state, "approved")
        pk = self.post("plan", signbank_id=42, text="Mijn zin.", pair_number=1, revision=pair["revision"])["id"]
        self.submit(pk, 1)
        self.post("approve", id=pk, version=2, published="1")
        updated, = self.pairs()
        self.assertTrue(updated["published"])
        self.assertNotEqual(pair["revision"], updated["revision"])
        self.post("plan", 409, signbank_id=42, text="Oud", pair_number=1, revision=pair["revision"])

    def test_permissions(self):
        self.post("plan", 400, signbank_id=42, text=" ")
        self.user.is_staff = False
        self.user.save()
        self.post("plan", 403, signbank_id=42, text="Test")
        self.assertFalse(PairedRecording.objects.exists())

    def test_pages(self):
        for name in ("signbank_examples", "examples_record", "examples_review"):
            self.assertContains(self.client.get(reverse(name)), 'id="paired-content-root"')
        response = self.client.get(reverse("paired_data"), {"section": "list", "q": "42"})
        self.assertEqual(response.json()["items"][0]["gloss"], "TEST")

    def test_existing_routes(self):
        old = reverse("signbank_example_sentence_pairs", args=[42])
        result = self.client.get(old).json()
        self.assertEqual(result["pairs"], self.pairs())
        self.assertTrue(result["canEdit"])
        self.assertEqual(result["planUrl"], self.url)
        direct = reverse("signbank_create_example_sentence_pair", args=[42])
        self.assertEqual(self.client.post(direct, {}).status_code, 409)
        self.assertEqual(self.pairs(), [])

    def test_video_access(self):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        url = reverse("paired_video", args=[pk])
        response = self.client.get(url)
        self.assertEqual(b"".join(response.streaming_content), b"fixture")
        self.user.is_staff = False
        self.user.save()
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(reverse("paired_data"), {"section": "review"}).status_code, 403)

    def test_publication_default_and_override(self):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.assertFalse(workflow.jobs.get(pk=pk).published)
        self.submit(pk, 1)
        self.post("approve", id=pk, version=2, published="1")
        for fields, expected in [({}, True), ({"published": "0"}, False)]:
            pair, = self.pairs()
            pk = self.post("plan", signbank_id=42, text="Mijn zin.",
                           pair_number=1, revision=pair["revision"])["id"]
            self.submit(pk, 1)
            rows = self.client.get(reverse("paired_data"), {"section": "review"}).json()["items"]
            self.assertTrue(rows[0]["published"])
            self.post("approve", id=pk, version=2, **fields)
            self.assertEqual(self.pairs()[0]["published"], expected)
