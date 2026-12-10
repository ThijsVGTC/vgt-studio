import os
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.conf import settings

from .signbank_service import SignbankService
from .signbank_video_archive import (
    _checked_copy,
    _sha256,
    _sync_directory,
)


class PairedVideoStorage:
    def __init__(self, content_type):
        self.content_type = content_type
        self.root = Path(
            getattr(settings, content_type.video_root_setting)
        ).resolve()
        self.archive_root = Path(
            getattr(settings, content_type.archive_root_setting)
        ).resolve()
        self.base_url = (
            getattr(settings, content_type.video_base_url_setting)
            .rstrip("/") + "/"
        )

        if (
            self.root.is_relative_to(self.archive_root)
            or self.archive_root.is_relative_to(self.root)
        ):
            raise ValueError(
                "Het videoarchief moet buiten de actieve videomap staan."
            )

    def _target_path(self, signbank_id, gloss, pair_number, version=None):
        if type(signbank_id) is not int or signbank_id <= 0:
            raise ValueError("Ongeldig Signbank-ID.")

        if type(pair_number) is not int or pair_number < 0:
            raise ValueError("Ongeldig paarnummer.")

        gloss = gloss.strip()

        if (
            not gloss
            or gloss in {".", ".."}
            or any(c in gloss for c in ("/", "\\", "\x00"))
        ):
            raise ValueError("Ongeldige GLOSS.")

        if version is not None and (
            not isinstance(version, str)
            or len(version) != 32
            or any(c not in "0123456789abcdef" for c in version)
        ):
            raise ValueError("Ongeldige videoversie.")

        suffix = f"-{version}" if version else ""
        filename = f"{gloss}-{pair_number}-{signbank_id}{suffix}.mp4"
        target = (
            self.root / gloss[:2].upper() / filename
        ).resolve()

        if not target.is_relative_to(self.root):
            raise ValueError("Ongeldig videopad.")

        return target

    def _url(self, path):
        relative = path.relative_to(self.root).as_posix()
        return self.base_url + quote(relative, safe="/")

    def store(self, prepared_video_path, signbank_id, gloss, pair_number):
        source = Path(prepared_video_path).resolve()

        if (
            not source.is_file()
            or source.suffix.lower() != ".mp4"
            or source.stat().st_size == 0
        ):
            raise ValueError(
                "Er is geen verwerkte MP4-video beschikbaar."
            )

        version = uuid4().hex
        target = self._target_path(
            signbank_id, gloss, pair_number, version
        )
        target.parent.mkdir(parents=True, exist_ok=True)

        temporary = None
        linked = False

        try:
            temporary = _checked_copy(source, target.parent)
            temporary.chmod(0o644)

            with temporary.open("rb") as video:
                os.fsync(video.fileno())

            os.link(temporary, target)
            linked = True
            _sync_directory(target.parent)

        except Exception:
            if linked:
                target.unlink(missing_ok=True)
            raise

        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

        return {
            "signbank_id": signbank_id,
            "gloss": gloss,
            "pair_number": pair_number,
            "version": version,
            "path": target,
            "url": self._url(target),
        }

    def archive(self, video_url):
        if not video_url or not video_url.strip():
            return None

        base = urlsplit(self.base_url)
        parsed = urlsplit(video_url.strip())

        if (
            parsed.scheme != base.scheme
            or parsed.netloc != base.netloc
            or not parsed.path.startswith(base.path)
        ):
            if self.content_type.allow_vimeo:
                return None

            raise ValueError(
                "Deze video hoort niet bij de eigen video-opslag."
            )

        candidate = self.root / unquote(
            parsed.path[len(base.path):]
        )

        if candidate.is_symlink():
            raise ValueError(
                "Een symbolische koppeling kan niet worden gearchiveerd."
            )

        source = candidate.resolve()

        if (
            not source.is_relative_to(self.root)
            or source.suffix.lower() != ".mp4"
        ):
            raise ValueError("Ongeldig videopad.")

        if not source.is_file() or source.stat().st_size == 0:
            raise ValueError(
                "De oude video ontbreekt of is leeg. "
                "Vervangen is gestopt."
            )

        directory = (
            self.archive_root
            / source.relative_to(self.root).parent
        )
        directory.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now(
            ZoneInfo("Europe/Brussels")
        ).strftime("%y-%m-%d-%H-%M-%S")

        archived = directory / (
            f"{source.stem}-{stamp}-{uuid4().hex}.mp4"
        )

        temporary = _checked_copy(source, directory)

        try:
            checksum = _sha256(temporary)
            os.link(temporary, archived)
            _sync_directory(directory)
        finally:
            temporary.unlink(missing_ok=True)

        return {
            "path": source,
            "url": self._url(source),
            "archive_path": archived,
            "sha256": checksum,
        }

    def _remove_if_unused(self, path, url, checksum=None):
        with SignbankService().write_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")

            referenced = conn.execute(
                """
                SELECT 1
                FROM dictionary_definition
                WHERE TRIM(text) = ?
                   OR instr(TRIM(text), ?) = 1
                   OR instr(TRIM(text), ?) = 1
                LIMIT 1
                """,
                (url, url + "?", url + "#"),
            ).fetchone()

            if referenced:
                return False

            if not path.exists():
                return True

            if checksum is not None and _sha256(path) != checksum:
                raise ValueError(
                    "De oude video is gewijzigd. "
                    "Het bestand blijft behouden."
                )

            path.unlink()
            _sync_directory(path.parent)

        return True

    def discard_unused(self, stored):
        expected = self._target_path(
            stored["signbank_id"],
            stored["gloss"],
            stored["pair_number"],
            stored.get("version"),
        )

        path = Path(stored["path"]).resolve()

        if path != expected or stored["url"] != self._url(expected):
            raise ValueError(
                "Videopad en videolink komen niet overeen."
            )

        return self._remove_if_unused(path, stored["url"])

    def discard_archived(self, archived):
        if archived is None:
            return False

        path = Path(archived["path"]).resolve()

        if (
            not path.is_relative_to(self.root)
            or archived["url"] != self._url(path)
        ):
            raise ValueError(
                "Ongeldig pad voor de oude video."
            )

        return self._remove_if_unused(
            path,
            archived["url"],
            archived["sha256"],
        )