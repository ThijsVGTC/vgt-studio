"""Controleer de archiefroute met tijdelijke bestanden, zonder Drive-verbinding."""
import hashlib
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import upload_signbank_archives as upload


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(upload, "ARCHIVE_BASE", self.base))
        self.files = {}
        for folder in ("glossvideo", "vbzvideo", "etymologyvideo"):
            path = self.base / folder / "TE" / "TEST-1.mp4"
            path.parent.mkdir(parents=True)
            path.write_bytes(folder.encode())
            self.files[folder] = path
        self.remote = {}
        self.invalid = False
        self.runner = self.enterContext(patch.object(upload, "run_rclone", side_effect=self.drive))

    def drive(self, binary, command, *args):
        if command == "copyto":
            self.assertIn("--immutable", args)
            self.remote[args[1]] = Path(args[0]).read_bytes()
            return ""
        self.assertEqual(command, "lsjson")
        content = self.remote[args[0]]
        return json.dumps(dict(IsDir=False, Size=len(content), ID="test",
                               Hashes={"MD5": "wrong" if self.invalid else hashlib.md5(content).hexdigest()}))

    def execute(self, *args):
        with patch.object(sys, "argv", ["test", "--rclone", sys.executable, *args]), redirect_stdout(io.StringIO()):
            return upload.main()

    def test_preview(self):
        self.assertEqual(self.execute(), 0)
        self.runner.assert_not_called()
        self.assertTrue(all(path.exists() for path in self.files.values()))

    def test_default_and_repeated_run(self):
        self.assertEqual(self.execute("--apply"), 0)
        self.assertEqual(self.remote, {f"vgtc:signbank/{name}/TE/TEST-1.mp4": name.encode()
                                       for name in ("glossvideo", "vbzvideo")})
        self.assertFalse(self.files["vbzvideo"].exists())
        self.assertTrue(self.files["etymologyvideo"].exists())
        self.assertEqual(self.execute("--apply"), 0)
        self.assertEqual(self.runner.call_count, 4)

    def test_bad_checksum_retains_source(self):
        self.invalid = True
        self.assertEqual(self.execute("--voorbeeldzinnen", "--apply"), 1)
        self.assertEqual(self.files["vbzvideo"].read_bytes(), b"vbzvideo")
        self.assertTrue(self.files["glossvideo"].exists())

    def test_separate_task(self):
        self.assertEqual(self.execute("--voorbeeldzinnen", "--apply"), 0)
        self.assertEqual(self.remote, {"vgtc:signbank/vbzvideo/TE/TEST-1.mp4": b"vbzvideo"})
        self.assertTrue(self.files["glossvideo"].exists())

    def test_existing_explicit_task(self):
        self.assertEqual(self.execute("--root", str(self.base / "etymologyvideo"),
                                      "--remote", "vgtc:signbank/etymologyvideo", "--apply"), 0)
        self.assertTrue(self.files["vbzvideo"].exists())
        self.assertEqual(self.remote, {"vgtc:signbank/etymologyvideo/TE/TEST-1.mp4": b"etymologyvideo"})
