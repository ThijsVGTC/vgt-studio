from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .capture_api import TOKEN_SCOPE
from .models import (
    AllowedGoogleEmail, CaptureUpload, EtymologyPairWorkflow, EtymologyRecording,
    EtymologyVideoAttempt, PairedAttempt, PairedRecording, RecordingItem, RecordingSeries,
    RecordingSeriesItem, SignbankEntry,
)
from .services.paired_content_types import EXAMPLE_SENTENCE

MP4_HEADER = b"\x00\x00\x00\x18ftypisom"


class CaptureAPITest(TestCase):
    def setUp(self):
        self.key = "capture-tests-only-" * 4
        self.enterContext(patch.dict("os.environ", {"VGT_CAPTURE_SIGNING_KEY": self.key}))
        self.user = get_user_model().objects.create_user("test-capture", email="test-capture@vgtc.be")
        self.allowed = AllowedGoogleEmail.objects.create(email=self.user.email)
        token = signing.dumps({"user": self.user.pk, "scope": TOKEN_SCOPE}, key=self.key, salt=TOKEN_SCOPE)
        self.auth = {"HTTP_AUTHORIZATION": "Bearer " + token}

    def member(self, kind, **target):
        batch = RecordingSeries.objects.create(kind=kind, name="Proefreeks", status="ONDERBROKEN")
        return RecordingSeriesItem.objects.create(series=batch, position=0, **target)

    def send(self, member, name, key=None):
        data = {"video": SimpleUploadedFile(name, MP4_HEADER, content_type="video/mp4")}
        return self.client.post(reverse("capture_upload", args=[member.pk]), data,
                                HTTP_IDEMPOTENCY_KEY=str(key or uuid4()), **self.auth)

    def test_api_does_not_accept_cookie_or_unlisted_user(self):
        endpoint = reverse("capture_series")
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.assertEqual(self.client.get(endpoint, **self.auth).status_code, 200)
        self.allowed.active = False
        self.allowed.save()
        self.assertEqual(self.client.get(endpoint, **self.auth).status_code, 403)

    def test_token_uses_capture_secret_only(self):
        token = signing.dumps({"user": self.user.pk, "scope": TOKEN_SCOPE}, salt=TOKEN_SCOPE)
        response = self.client.get(reverse("capture_series"), HTTP_AUTHORIZATION="Bearer " + token)
        self.assertEqual(response.status_code, 401)

    def test_gloss_preserves_exact_target_and_retry_receipt(self):
        item = RecordingItem.objects.create(gloss_id="KIJKEN-A", signbank_id=7270)
        member = self.member("GLOSS", recording_item=item)
        response = self.client.get(reverse("capture_series"), **self.auth)
        description = response.json()["series"][0]["items"][0]
        self.assertEqual(description["filename"], "KIJKEN-A-7270.mp4")
        self.assertEqual(self.send(member, "ANDERS-7270.mp4").status_code, 409)
        take = uuid4()
        with TemporaryDirectory() as directory:
            prepared = Path(directory) / "prepared.mp4"
            prepared.write_bytes(MP4_HEADER)
            with self.settings(MEDIA_ROOT=directory), \
                    patch("recordings.etymology_bulk_upload_views.prepare_signbank_video") as convert, \
                    patch("recordings.thumbnail_utils.generate_thumbnail_for_item"):
                convert.return_value.__enter__.return_value = prepared
                response = self.send(member, description["filename"], take)
                self.assertEqual(response.status_code, 200, response.content)
                retry = self.send(member, description["filename"], take)
                self.assertEqual(retry.json(), response.json())
                self.assertEqual(convert.call_count, 1)
        item.refresh_from_db()
        member.refresh_from_db()
        self.assertEqual(item.new_video_status, "WACHT_OP_CONTROLE")
        self.assertEqual(item.video_uploaded_by, self.user.username)
        self.assertTrue(member.processed)
        self.assertEqual(member.series.status, "VOLTOOID")
        self.assertEqual(CaptureUpload.objects.count(), 1)

    def test_example_enters_existing_review_queue(self):
        job = PairedRecording.objects.create(kind=EXAMPLE_SENTENCE.key, signbank_id=6,
                                             gloss="VOORBEELD", text="Voorbeeldzin.", created_by=self.user.pk)
        member = self.member("EXAMPLE", paired_recording=job)
        with TemporaryDirectory() as directory:
            path = Path(directory)
            prepared = path / "prepared.mp4"
            prepared.write_bytes(MP4_HEADER)
            with self.settings(BASE_DIR=path), patch("recordings.paired_views.prepare_signbank_video") as convert:
                convert.return_value.__enter__.return_value = prepared
                response = self.send(member, f"VOORBEELD-vbz-nieuw{job.pk}.mp4")
                self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(PairedAttempt.objects.get(job=job).status, "PENDING")

    def test_etymology_enters_existing_review_queue(self):
        entry = SignbankEntry.objects.create(signbank_id=7, gloss="HERKOMST")
        source = EtymologyPairWorkflow.objects.create(signbank_entry=entry, pair_number=2)
        job = EtymologyRecording.objects.create(workflow=source)
        member = self.member("ETYMOLOGY", etymology_recording=job)
        pair = [{"pairNumber": 2, "revision": "a" * 64, "ambiguous": False}]
        with TemporaryDirectory() as directory:
            prepared = Path(directory) / "prepared.mp4"
            prepared.write_bytes(MP4_HEADER)
            with self.settings(MEDIA_ROOT=directory), \
                    patch("recordings.capture_api.get_etymology_pairs", return_value=pair), \
                    patch("recordings.etymology_recording_upload_views.get_etymology_pairs", return_value=pair), \
                    patch("recordings.etymology_recording_upload_views.prepare_signbank_video") as convert:
                convert.return_value.__enter__.return_value = prepared
                response = self.send(member, "HERKOMST-ety-2.mp4")
                self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(EtymologyVideoAttempt.objects.get(recording=job).review_status, "PENDING")
