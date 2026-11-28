"""Media storage + image hygiene + signed URLs.

- Storage is an adapter (LocalStorage now; S3/R2/GCS later, same 3 methods).
- Every upload is decoded by Pillow (rejects non-images and decompression
  bombs), EXIF-stripped (phone photos carry GPS), size-capped and re-encoded
  as JPEG. We never store or serve the bytes the client sent.
- Served through short-lived HMAC-signed URLs so `<img src>` works without a
  bearer header; the same URLs can later be shown to farmers.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO: multi-picture JPEG from some phones
MAX_PIXELS = 40_000_000  # about 7300 x 5500; beyond this Pillow refuses (bomb guard)
KEY_RE = re.compile(r"^[0-9a-f-]{36}/[0-9a-f-]{36}\.jpg$")


class MediaError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Storage(Protocol):
    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes | None: ...
    def delete(self, key: str) -> None: ...
    def list_keys(self) -> Iterator[tuple[str, float, bool]]: ...
    def delete_tmp(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        if not KEY_RE.match(key):
            raise MediaError("bad_key")
        p = (self.root / key).resolve()
        if self.root not in p.parents:  # belt-and-braces against path traversal
            raise MediaError("bad_key")
        return p

    def put(self, key: str, data: bytes) -> None:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)

    def get(self, key: str) -> bytes | None:
        p = self._path(key)
        return p.read_bytes() if p.exists() else None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def list_keys(self) -> Iterator[tuple[str, float, bool]]:
        """(key, mtime, is_tmp) for every stored file; tmp keys end in .tmp (half-written puts)."""
        if not self.root.exists():
            return
        for p in self.root.glob("*/*"):
            if not p.is_file():
                continue
            key = f"{p.parent.name}/{p.name}"
            if p.suffix == ".tmp":
                yield key, p.stat().st_mtime, True
            elif KEY_RE.match(key):
                yield key, p.stat().st_mtime, False

    def delete_tmp(self, key: str) -> None:
        base = key[:-4] + ".jpg" if key.endswith(".tmp") else key
        self._path(base).with_suffix(".tmp").unlink(missing_ok=True)


@lru_cache
def get_storage() -> Storage:
    return LocalStorage(settings.media_dir)


@dataclass
class CleanImage:
    data: bytes
    width: int
    height: int


def clean_image(raw: bytes) -> CleanImage:
    if len(raw) > settings.media_max_upload_bytes:
        raise MediaError("image_too_large")
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(raw)) as src:
            if src.format not in ALLOWED_FORMATS:
                raise MediaError("unsupported_image")
            im = ImageOps.exif_transpose(src)  # keep orientation, then drop all metadata
            im = im.convert("RGB")
            im.thumbnail((settings.media_max_side, settings.media_max_side))
            out = io.BytesIO()
            im.save(out, "JPEG", quality=82, optimize=True)  # no exif passed: stripped
            return CleanImage(out.getvalue(), im.width, im.height)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise MediaError("unsupported_image") from None


def _sig(key: str, exp: int) -> str:
    msg = f"media:{key}:{exp}".encode()
    return hmac.new(settings.jwt_secret.encode(), msg, hashlib.sha256).hexdigest()[:32]


def signed_url(key: str, ttl: int | None = None) -> str:
    exp = int(time.time()) + (ttl or settings.media_url_ttl_seconds)
    return f"/v1/media/{key}?exp={exp}&sig={_sig(key, exp)}"


def verify(key: str, exp: int, sig: str) -> bool:
    return exp >= int(time.time()) and hmac.compare_digest(sig, _sig(key, exp))
