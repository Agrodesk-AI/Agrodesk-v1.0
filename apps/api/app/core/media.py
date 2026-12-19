"""Media storage + image hygiene + signed URLs.

- Storage is an adapter: LocalStorage for dev, S3Storage for production (works
  with AWS S3 and Cloudflare R2). Same 5 methods on each backend.
- Every upload is decoded by Pillow (rejects non-images and decompression
  bombs), EXIF-stripped (phone photos carry GPS), size-capped and re-encoded
  as JPEG. We never store or serve the bytes the client sent.
- Served through short-lived signed URLs: HMAC for local, S3 presigned for S3/R2.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

log = logging.getLogger("media")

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


class S3Storage:
    """S3-compatible object storage (AWS S3, Cloudflare R2, MinIO)."""

    def __init__(
        self,
        *,
        bucket: str,
        region: str = "auto",
        endpoint_url: str = "",
        access_key_id: str = "",
        secret_access_key: str = "",
        prefix: str = "media/",
    ) -> None:
        import boto3
        from botocore.config import Config

        kwargs: dict[str, str] = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if access_key_id:
            kwargs["aws_access_key_id"] = access_key_id
            kwargs["aws_secret_access_key"] = secret_access_key
        self._client = boto3.client("s3", config=Config(signature_version="s3v4"), **kwargs)
        self._bucket = bucket
        self._prefix = prefix

    def _obj_key(self, key: str) -> str:
        if not KEY_RE.match(key):
            raise MediaError("bad_key")
        return f"{self._prefix}{key}"

    def put(self, key: str, data: bytes) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=self._obj_key(key),
            Body=data,
            ContentType="image/jpeg",
        )

    def get(self, key: str) -> bytes | None:
        try:
            resp = self._client.get_object(Bucket=self._bucket, Key=self._obj_key(key))
            return resp["Body"].read()
        except self._client.exceptions.NoSuchKey:
            return None

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=self._obj_key(key))

    def list_keys(self) -> Iterator[tuple[str, float, bool]]:
        """List all stored keys under the prefix."""
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self._bucket, Prefix=self._prefix):
            for obj in page.get("Contents", []):
                raw = obj["Key"].removeprefix(self._prefix)
                mtime = obj["LastModified"].timestamp()
                if raw.endswith(".tmp"):
                    yield raw, mtime, True
                elif KEY_RE.match(raw):
                    yield raw, mtime, False

    def delete_tmp(self, key: str) -> None:
        base = key[:-4] + ".jpg" if key.endswith(".tmp") else key
        tmp_key = self._obj_key(base).replace(".jpg", ".tmp")
        self._client.delete_object(Bucket=self._bucket, Key=tmp_key)

    def presigned_upload(self, key: str, size: int, ttl: int) -> str:
        return self._client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self._bucket,
                "Key": self._obj_key(key).removesuffix(".jpg") + ".tmp",
                "ContentType": "application/octet-stream",
                "ContentLength": size,
                "IfNoneMatch": "*",
            },
            ExpiresIn=ttl,
        )

    def read_staged(self, key: str, size: int) -> bytes:
        try:
            response = self._client.get_object(
                Bucket=self._bucket, Key=self._obj_key(key).removesuffix(".jpg") + ".tmp"
            )
        except self._client.exceptions.NoSuchKey:
            raise MediaError("media_upload_missing") from None
        body = response["Body"]
        try:
            if response["ContentLength"] != size:
                raise MediaError("media_upload_size_mismatch")
            data = body.read(size + 1)
            if len(data) != size:
                raise MediaError("media_upload_size_mismatch")
            return data
        finally:
            body.close()

    def presigned_url(self, key: str, ttl: int) -> str:
        """Generate a presigned GET URL for direct browser access."""
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": self._obj_key(key)},
            ExpiresIn=ttl,
        )


@lru_cache
def get_storage() -> Storage:
    """Factory: returns LocalStorage or S3Storage based on MEDIA_STORAGE setting."""
    name = (settings.media_storage or "local").lower()
    if name == "local":
        if settings.env in {"prod", "production", "staging"}:
            raise RuntimeError("MEDIA_STORAGE=s3 is required for deployed environments")
        return LocalStorage(settings.media_dir)
    if name == "s3":
        if not settings.s3_bucket:
            raise RuntimeError("S3_BUCKET is required when MEDIA_STORAGE=s3")
        return S3Storage(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
            prefix=settings.s3_prefix,
        )
    raise RuntimeError(f"unknown media_storage: {name}")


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
    """HMAC-signed local URL, or S3 presigned URL when using S3 storage."""
    effective_ttl = ttl or settings.media_url_ttl_seconds
    storage = get_storage()
    if isinstance(storage, S3Storage):
        return storage.presigned_url(key, effective_ttl)
    exp = int(time.time()) + effective_ttl
    return f"/v1/media/{key}?exp={exp}&sig={_sig(key, exp)}"


def verify(key: str, exp: int, sig: str) -> bool:
    return exp >= int(time.time()) and hmac.compare_digest(sig, _sig(key, exp))


def owned_key(value: str | None, dealer_id: object) -> str | None:
    """Extract an app-managed image key from either a key or a persisted URL."""
    if not value:
        return None
    try:
        path = urlsplit(value).path
    except ValueError:
        return None
    key = "/".join(path.split("/")[-2:])
    return key if KEY_RE.fullmatch(key) and key.startswith(f"{dealer_id}/") else None


def refreshed_url(value: str | None, dealer_id: object) -> str | None:
    key = owned_key(value, dealer_id)
    return signed_url(key) if key else value
