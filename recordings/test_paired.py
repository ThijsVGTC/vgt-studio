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
        # verwijderd stukje + waarom: zonder voorbeeldzin verschijnt een gebaar niet in het overzicht.
        #         self.assertEqual(response.json()["items"][0]["gloss"], "TEST")
        self.assertEqual(response.json()["rows"], [])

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

    def test_review_navigation(self):
        for route in ("video_review_overview", "examples_review", "etymology_video_review"):
            self.assertContains(self.client.get(reverse(route)), 'id="video-review-tabs"', count=1)
        self.assertNotContains(self.client.get(reverse("signbank_examples")), 'id="video-review-tabs"')

    def test_direct_save_and_table(self):
        from django.core import mail
        from .models import StudioNotification
        from .services.example_notifications import notify_new

        table = reverse("examples_data")
        self.assertEqual(self.client.get(table).json()["rows"], [])
        with patch("recordings.example_editor.get_signbank_identity", return_value=SimpleNamespace(signbank_id=5)), \
             patch("recordings.example_editor.call_command"), \
             patch("recordings.example_editor.prepare_signbank_video",
                   return_value=nullcontext(workflow.directory.parents[2] / "prepared.mp4")):
            url = reverse("examples_save", args=[42])
            result = self.client.post(url, {"text": "Een voorbeeld.", "source_type": "upload",
                                            "video": SimpleUploadedFile("test.mp4", b"fixture")})
            self.assertEqual(result.status_code, 200, result.content)
            pair, = self.pairs()
            result = self.client.post(url, {"text": "Nieuwe tekst.", "source_type": "keep",
                                             "pair_number": 1, "expected_revision": pair["revision"]})
            self.assertEqual(result.status_code, 200, result.content)
        row, = self.client.get(table, {"q": "Nieuwe tekst"}).json()["rows"]
        self.assertEqual(row["gloss"], "TEST")
        self.assertEqual(row["texts"][0]["text"], "Nieuwe tekst.")
        self.assertEqual(self.client.get(reverse("signbank_etymology_data")).json()["rows"], [])
        preview = self.client.get(row["videos"][0]["preview"])
        self.assertEqual(b"".join(preview.streaming_content), b"fixture")
        notify_new(42, "TEST", 1)
        self.assertEqual(StudioNotification.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["thijs.vandamme@vgtc.be"])
        self.assertEqual(self.client.get(reverse("notification_list")).json()["items"], [])
        self.user.email = "thijs.vandamme@vgtc.be"
        self.user.save()
        from .models import AllowedGoogleEmail
        AllowedGoogleEmail.objects.create(email=self.user.email)
        notice, = self.client.get(reverse("notification_list")).json()["items"]
        self.assertIn(reverse("signbank_examples"), notice["targetUrl"])

    def test_planning_notifications_and_bulk(self):
        from django.core import mail
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        self.assertEqual(len(mail.outbox), 0)
        self.post("approve", id=pk, version=2)
        self.assertEqual(len(mail.outbox), 1)
        for _ in range(2):
            result = self.client.post(reverse("examples_bulk"), {"pairs": '[{"signbank_id":42,"pair_number":1}]'})
            self.assertEqual(result.status_code, 200, result.content)
        queued, = workflow.jobs.filter(state="planned")
        self.submit(queued.pk, 1)
        self.post("approve", id=queued.pk, version=2)
        self.assertEqual(len(mail.outbox), 1)

    def test_new_gloss_and_pair_transaction(self):
        from .services.signbank_creation import create_signbank_entry
        root = workflow.directory.parents[2]
        videos = root / "glossvideo"
        videos.mkdir()
        def insert(conn, data, user):
            conn.execute("INSERT INTO dictionary_gloss VALUES(43, 'NIEUW', NULL)")
            return 43
        with patch.dict(os.environ, SIGNBANK_VIDEO_ROOT=str(videos)), \
             patch("recordings.services.signbank_creation.insert_signbank_entry", side_effect=insert):
            with self.assertRaises(ValueError):
                create_signbank_entry({"gloss": "NIEUW"}, 5, root / "prepared.mp4",
                                      prepared_example_path=root / "prepared.mp4")
            create_signbank_entry({"gloss": "NIEUW", "example_text": "Nieuwe zin."}, 5,
                                  root / "prepared.mp4", prepared_example_path=root / "prepared.mp4")
        from .services.paired_content_pairs import get_pairs
        pair, = get_pairs(workflow.content, 43)
        self.assertEqual(pair["texts"][0]["text"], "Nieuwe zin.")
        self.assertTrue(pair["complete"])
        self.assertFalse(pair["published"])

    def test_record_tabs_and_bulk(self):
        for route in ("recording_list", "etymology_recording_list", "examples_record"):
            page = self.client.get(reverse(route))
            self.assertContains(page, 'id="recording-tabs"', count=1)
            self.assertContains(page, 'data-bulk-upload="/opnames/bulk-upload/"')
        self.assertContains(self.client.get(reverse("paired_bulk")), 'id="etymology-bulk-upload-react"')
        self.assertEqual(self.client.get(reverse("paired_bulk_config")).json()["urls"]["submit"],
                         reverse("paired_bulk_file"))

    def capture(self, pk):
        import json
        result = self.client.post(reverse("example_start"), {"recording_ids": json.dumps([pk])}).json()
        self.assertTrue(result["success"], result)
        screen = result["redirectUrl"]
        self.assertContains(self.client.get(screen), "etymology-recording-react-screen")
        info = self.client.get(screen.replace("/opnemen/", "/opnemen/data/")).json()
        self.assertTrue(info["series"]["canApprove"])
        body = {"expected_revision": info["pair"]["revision"], "expected_updated_at": info["recording"]["updatedAt"]}
        action = info["series"]["approveUrl"]
        report = self.client.post(action, body).json()
        self.assertTrue(report["success"], report)
        self.assertEqual(self.client.post(action, body).status_code, 409)
        self.assertContains(self.client.get(report["redirectUrl"]), "etymology-series-react-report")
        return info["recording"]["filename"]

    def upload(self, name, status=200):
        result = self.client.post(reverse("paired_bulk_file"), {"video": SimpleUploadedFile(name, b"fixture")})
        self.assertEqual(result.status_code, status, result.content)
        return result.json()

    def test_series_to_review(self):
        from django.core import mail
        from django.core.management import call_command
        pk = self.post("plan", signbank_id=42, text="Eerste zin.")["id"]
        listing = reverse("example_recordings_data")
        row, = self.client.get(listing).json()["rows"]
        params = dict(recording_by="Tester", recording_date="2026-12-16", expected_updated_at=row["updatedAt"])
        self.assertTrue(self.client.post(row["planUrl"], params).json()["success"])
        self.assertEqual(self.client.post(row["planUrl"], params).status_code, 409)
        row, = self.client.get(listing, {"tab": "PLANNED"}).json()["rows"]
        self.assertEqual(row["recordingBy"], "Tester")
        self.upload(row["filename"], 409)
        name = self.capture(pk)
        self.assertEqual(name, f"TEST-vbz-nieuw{pk}.mp4")
        self.upload("TEST-ety-1.mp4", 409)
        self.upload("TEST-vbz-1.mp4", 409)
        self.upload("TEST-vbz-nieuw1.mov", 400)
        self.upload(name)
        self.upload(name, 409)
        review = reverse("example_review_data")
        with patch("recordings.paired_recordings.get_signbank_identity", return_value=True):
            current, = self.client.get(review).json()["rows"]
            self.assertTrue(current["canApprove"])
            self.post("reject", id=pk, version=current["version"], remarks="Nogmaals.")
            self.assertEqual(len(mail.outbox), 0)
            row, = self.client.get(listing, {"tab": "PLANNED"}).json()["rows"]
            self.assertEqual(row["remarks"], "Nogmaals.")
            self.upload(self.capture(pk))
            current, = self.client.get(review).json()["rows"]
            self.post("approve", id=pk, version=current["version"], published="1")
            self.assertEqual(len(mail.outbox), 1)
            for code in ("APPROVED", "REJECTED"):
                old, = self.client.get(review, {"status": code}).json()["rows"]
                self.assertEqual(old["status"], code)
                self.assertFalse(old["canApprove"])
                self.assertEqual(self.client.get(old["newVideoUrl"]).status_code, 200)
        pair, = self.pairs()
        self.assertTrue(pair["published"])
        second = self.post("plan", signbank_id=42, text="Heropname.", pair_number=1, revision=pair["revision"])["id"]
        self.assertEqual(self.capture(second), "TEST-vbz-1.mp4")
        self.upload("TEST-vbz-1.mp4")
        self.assertTrue(self.client.get(review).json()["rows"][0]["published"])

    def test_pause_resume_skip(self):
        import json
        ids = [self.post("plan", signbank_id=42, text=t)["id"] for t in ("Een", "Twee")]
        result = self.client.post(reverse("example_start"), {"recording_ids": json.dumps(ids)}).json()
        def info(target):
            return self.client.get(target.replace("/opnemen/", "/opnemen/data/")).json()["series"]
        first = info(result["redirectUrl"])
        second = self.client.post(first["skipUrl"], {"remark": "Later"}).json()["redirectUrl"]
        self.assertEqual(info(second)["skipped"], 1)
        report = self.client.post(info(second)["stopUrl"]).json()["redirectUrl"]
        data = self.client.get(report+"data/").json()
        self.assertEqual(data["status"], "ONDERBROKEN")
        self.assertEqual(self.client.post(data["urls"]["resume"]).json()["redirectUrl"], second)
        self.assertEqual(self.client.post(data["urls"]["restart"]).json()["redirectUrl"], result["redirectUrl"])

    @patch("recordings.etymology_pair_views.call_command")
    @patch("recordings.etymology_pair_views.get_signbank_identity", return_value=SimpleNamespace(signbank_id=5))
    def test_delete_is_scoped_and_versioned(self, identity, sync):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        self.post("approve", id=pk, version=2)
        with sqlite3.connect(os.environ["SIGNBANK_DB_PATH"]) as conn:
            conn.execute("INSERT INTO dictionary_definition VALUES(NULL,42,'etymology_text','Herkomst',1,1)")
        detail = self.client.get(reverse("paired_detail", args=[42])).json()
        url = detail["deleteUrl"]
        params = dict(pair_number=1, expected_revision="oud")
        self.assertEqual(self.client.post(url, params).status_code, 400)
        params["expected_revision"] = self.pairs()[0]["revision"]
        result = self.client.post(url, params)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(self.pairs(), [])
        ety, = self.client.get(reverse("signbank_etymology_pairs", args=[42])).json()["pairs"]
        params["expected_revision"] = ety["revision"]
        result = self.client.post(reverse("signbank_delete_etymology_pair", args=[42]), params)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(self.client.get(reverse("signbank_etymology_pairs", args=[42])).json()["pairs"], [])

    def test_gloss_queue(self):
        from .models import RecordingItem
        self.enterContext(self.settings(MEDIA_ROOT=Path(os.environ["SIGNBANK_DB_PATH"]).parent / "media"))
        for number in [42, 43]:
            RecordingItem.objects.create(signbank_id=number, gloss_id="TEST", signbank_entry=SignbankEntry.objects.first() if number == 42 else None,
                new_video=SimpleUploadedFile(f"{number}.mp4", b"fixture"), new_video_status="WACHT_OP_CONTROLE")
        url = reverse("gloss_review_data")
        first, second = self.client.get(url).json()["rows"]
        self.assertEqual(self.client.post(first["approveUrl"], {}).status_code, 409)
        self.assertTrue(self.client.post(first["approveUrl"], dict(expected_updated_at=first["updatedAt"])).json()["ok"])
        self.assertEqual(self.client.get(url).json()["rows"], [second])
        params = dict(expected_updated_at=second["updatedAt"], remarks="Herneem.")
        self.assertTrue(self.client.post(second["rejectUrl"], params).json()["ok"])
        self.assertEqual(self.client.get(url).json()["rows"], [])
        rejected, = self.client.get(url, {"status": "REJECTED"}).json()["rows"]
        self.assertTrue(self.client.post(rejected["reopenUrl"], dict(expected_updated_at=rejected["updatedAt"])).json()["ok"])
        self.assertEqual(self.client.get(url).json()["rows"][0]["id"], second["id"])

    def test_review_mount(self):
        self.assertContains(self.client.get(reverse("video_review_overview")), 'id="gloss-review-root"')

    @patch("recordings.etymology_pair_views.get_signbank_identity", return_value=SimpleNamespace(signbank_id=5))
    def test_open_recording_blocks_removal(self, identity):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        self.post("approve", id=pk, version=2)
        pair, = self.pairs()
        self.post("plan", signbank_id=42, text="Mijn zin.", pair_number=1, revision=pair["revision"])
        url = self.client.get(reverse("paired_detail", args=[42])).json()["deleteUrl"]
        response = self.client.post(url, dict(pair_number=1, expected_revision=pair["revision"]))
        self.assertContains(response, "opname", status_code=400)
        self.assertEqual(self.pairs(), [pair])

    @patch("recordings.etymology_bulk_upload_views.prepare_signbank_video")
    @patch("recordings.thumbnail_utils.generate_thumbnail_for_item")
    def test_bulk_gloss_names(self, thumbnail, prepare):
        from .models import RecordingItem
        root = Path(os.environ["SIGNBANK_DB_PATH"]).parent
        self.enterContext(self.settings(MEDIA_ROOT=root / "media"))
        prepare.side_effect = lambda f: nullcontext(root / "prepared.mp4")
        def upload(name):
            return self.client.post(reverse("paired_bulk_file"), {"video": SimpleUploadedFile(name, b"fixture")})
        for number, name in enumerate(["TEST-A.mp4", "TEST-B-43.MP4", "44.mp4"], 42):
            item = RecordingItem.objects.create(signbank_id=number, gloss_id="TEST-" + chr(number + 23))
            self.assertEqual(upload(f"FOUT-{number}.mp4").status_code, 409)
            self.assertEqual(upload(name).status_code, 200)
            item.refresh_from_db()
            self.assertEqual(item.new_video_status, "WACHT_OP_CONTROLE")
            self.assertEqual(upload(name).status_code, 409)
        self.assertEqual(upload("TEST-A.mov").status_code, 400)
        self.assertEqual(self.client.get(reverse("gloss_review_data")).json()["filteredCount"], 3)

    def test_example_editorial_status(self):
        pk = self.post("plan", signbank_id=42, text="Mijn zin.")["id"]
        self.submit(pk, 1)
        self.post("approve", id=pk, version=2, published="1")
        table = reverse("examples_data")
        row, = self.client.get(table).json()["rows"]
        self.assertTrue(row["published"])
        payload = dict(status="DISCUSS", expected_status=row["status"], editorial_revision=row["editorial_revision"])
        result = self.client.post(row["status_url"], payload)
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(self.client.post(row["status_url"], payload).status_code, 409)
        updated, = self.client.get(table, {"status": "DISCUSS"}).json()["rows"]
        self.assertEqual(updated["status_label"], "Te bespreken")
        self.assertTrue(self.pairs()[0]["published"])
        self.post("plan", signbank_id=42, text="Mijn zin.", pair_number=1, revision=self.pairs()[0]["revision"])
        queued, = self.client.get(table).json()["rows"]
        self.assertEqual(queued["status"], "QUEUED")
        self.assertIsNone(queued["status_url"])
        payload.update(expected_status="QUEUED", status="APPROVED")
        self.assertEqual(self.client.post(row["status_url"], payload).status_code, 409)

    def test_legacy_review_urls(self):
        from .models import RecordingItem
        item = RecordingItem.objects.create(signbank_id=42, gloss_id="TEST", new_video="test.mp4",
                                            new_video_status="GOEDGEKEURD")
        self.assertRedirects(self.client.get(reverse("video_review_item", args=[42])),
                             reverse("video_review_overview") + f"?item={item.pk}")
        self.assertRedirects(self.client.get(reverse("video_review")), reverse("video_review_overview") + "?start=1")
        result = self.client.get(reverse("gloss_review_data"), {"item": item.pk}).json()
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(result["rows"][0]["id"], item.pk)

    def test_production_example_recipient(self):
        from django.core import mail
        from .models import StudioNotification
        from .services.example_notifications import notify_new
        # Test uitsluitend met het tijdelijke geheugenpostvak van Django.
        recipient = "caro.brosens@vgtc.be"
        with self.settings(EXAMPLE_RECIPIENT=recipient, MAILERS={
                "default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}):
            notify_new(42, "TEST", 1)
            notify_new(42, "TEST", 1)
            self.assertEqual(StudioNotification.objects.get().recipient_email, recipient)
            self.assertEqual([message.to for message in mail.outbox], [[recipient]])

    def test_etymology_mail_only_new_after_baseline(self):
        from django.core import mail
        from .services.etymology_notifications import _scan
        recipient = "sam.vertraete@vgtc.be"
        with self.settings(EXAMPLE_TEST_MODE=False, MAILERS={
                "default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}):
            with self.captureOnCommitCallbacks(execute=True):
                self.assertTrue(_scan(recipient)["baseline"])
                with sqlite3.connect(os.environ["SIGNBANK_DB_PATH"]) as db:
                    db.execute("INSERT INTO dictionary_definition VALUES(NULL,42,'etymology_text','Test',1,0)")
                self.assertEqual(_scan(recipient)["notifications"], 1)
                self.assertEqual(_scan(recipient)["notifications"], 0)
                self.assertFalse(mail.outbox)
            self.assertEqual([msg.to for msg in mail.outbox], [[recipient]])
            self.assertIn("/signbank/etymologie/?q=TEST", mail.outbox[0].body)
