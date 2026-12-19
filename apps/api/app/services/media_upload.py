"""Bind a short-lived direct-upload ticket to the authenticated write target."""

import hashlib
import hmac
import re
import time
from uuid import UUID, uuid4

from anyio import to_thread
from fastapi import HTTPException, UploadFile

from app.core import media
from app.core.config import settings
from app.schemas.media import MediaUploadOut

UPLOAD_TTL = 300


def _signature(*, dealer: str, actor: str, target: str, claims: str) -> str:
    message = f"staged-media:{dealer}:{actor}:{target}:{claims}"
    return hmac.new(settings.jwt_secret.encode(), message.encode(), hashlib.sha256).hexdigest()


def prepare(size: int, *, dealer: str, actor: str, target: str) -> MediaUploadOut | None:
    if size > settings.media_max_upload_bytes:
        raise HTTPException(413, "file_too_large")
    storage = media.get_storage()
    if not isinstance(storage, media.S3Storage):
        return None
    object_id = uuid4()
    claims = f"{object_id}.{int(time.time()) + UPLOAD_TTL}.{size}"
    signature = _signature(dealer=dealer, actor=actor, target=target, claims=claims)
    return MediaUploadOut(
        ticket=f"{claims}.{signature}",
        url=storage.presigned_upload(f"{dealer}/{object_id}.jpg", size, UPLOAD_TTL),
        headers={"Content-Type": "application/octet-stream", "If-None-Match": "*"},
    )


async def read(
    file: UploadFile | None,
    ticket: str | None,
    *,
    dealer: str,
    actor: str,
    target: str,
) -> tuple[bytes, UUID | None]:
    if (file is None) == (ticket is None):
        raise HTTPException(422, "media_upload_input")
    if file is not None:
        data = await file.read(settings.media_max_upload_bytes + 1)
        if len(data) > settings.media_max_upload_bytes:
            raise HTTPException(413, "file_too_large")
        return data, None

    assert ticket is not None
    try:
        claims, signature = ticket.rsplit(".", 1)
        key, expires, length = claims.split(".")
        object_id, expires_at, size = UUID(key), int(expires), int(length)
    except ValueError:
        raise HTTPException(422, "media_upload_ticket_invalid") from None
    expected = _signature(dealer=dealer, actor=actor, target=target, claims=claims)
    if not re.fullmatch(r"[0-9a-f]{64}", signature) or not hmac.compare_digest(signature, expected):
        raise HTTPException(404, "not_found")
    storage = media.get_storage()
    if expires_at <= int(time.time()) or not isinstance(storage, media.S3Storage):
        raise HTTPException(409, "media_upload_expired")
    if not 0 < size <= settings.media_max_upload_bytes:
        raise HTTPException(413, "file_too_large")
    try:
        data = await to_thread.run_sync(storage.read_staged, f"{dealer}/{object_id}.jpg", size)
        return data, object_id
    except media.MediaError as error:
        raise HTTPException(409, error.code) from None
