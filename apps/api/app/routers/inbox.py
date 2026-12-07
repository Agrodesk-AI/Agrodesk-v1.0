from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.config import settings
from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.schemas.inbox import (
    AssignIn,
    InboxSummaryOut,
    OwnershipOut,
    ReplyIn,
    ReplyOut,
    ThreadOut,
    ThreadSummaryOut,
)
from app.services import inbox_service

router = APIRouter(prefix="/v1/inbox", tags=["inbox"])

# Same people who work leads; service/recovery staff don't run sales chats.
staff = require_role("owner", "sales")
owner = require_role("owner")


def _raise(e: inbox_service.InboxError):
    raise HTTPException(e.status, e.code) from None


@router.get("/summary", response_model=InboxSummaryOut)
async def summary(
    _: dict = Depends(staff), session: AsyncSession = Depends(get_session_tenant)
) -> InboxSummaryOut:
    return InboxSummaryOut(needs_human=await inbox_service.needs_human_count(session))


@router.get("", response_model=list[ThreadSummaryOut])
async def list_threads(
    view: Literal["needs_human", "all"] = Query("needs_human"),
    limit: int = Query(50, ge=1, le=100),
    _: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> list[dict]:
    return await inbox_service.list_threads(session, view=view, limit=limit)


@router.get("/{customer_id}", response_model=ThreadOut)
async def get_thread(
    customer_id: UUID,
    _: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> dict:
    try:
        return await inbox_service.get_thread(session, customer_id)
    except inbox_service.InboxError as e:
        _raise(e)


@router.post("/{customer_id}/reply", response_model=ReplyOut, status_code=201)
async def reply(
    customer_id: UUID,
    body: ReplyIn,
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> ReplyOut:
    try:
        row = await inbox_service.reply(
            session,
            customer_id,
            user_id=UUID(principal["user_id"]),
            body=body.body.strip(),
            client_key=body.client_key,
        )
    except inbox_service.InboxError as e:
        _raise(e)
    return ReplyOut(outbox_id=row.id, status=row.status)


@router.post("/{customer_id}/reply-media", response_model=ReplyOut, status_code=201)
async def reply_media(
    customer_id: UUID,
    file: UploadFile = File(...),
    caption: str = Form(""),
    client_key: str = Form(...),
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> ReplyOut:
    """Send a photo to a customer's WhatsApp thread."""
    raw = await file.read()
    if len(raw) > settings.media_max_upload_bytes:
        raise HTTPException(413, "file_too_large")
    try:
        row = await inbox_service.reply_media(
            session,
            customer_id,
            user_id=UUID(principal["user_id"]),
            raw_image=raw,
            caption=caption.strip(),
            client_key=client_key,
        )
    except media.MediaError:
        raise HTTPException(422, "unsupported_image") from None
    except inbox_service.InboxError as e:
        _raise(e)
    return ReplyOut(outbox_id=row.id, status=row.status)


@router.post("/{customer_id}/assign", response_model=OwnershipOut)
async def assign(
    customer_id: UUID,
    body: AssignIn,
    principal: dict = Depends(owner),
    session: AsyncSession = Depends(get_session_tenant),
) -> OwnershipOut:
    """Owner assigns a staff member to handle this chat thread."""
    try:
        lead = await inbox_service.assign(
            session, customer_id, assignee_id=body.user_id, actor_id=UUID(principal["user_id"])
        )
    except inbox_service.InboxError as e:
        _raise(e)
    return OwnershipOut(lead_id=lead.id, needs_human=lead.needs_human)


@router.post("/{customer_id}/take-over", response_model=OwnershipOut)
async def take_over(
    customer_id: UUID,
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> OwnershipOut:
    try:
        lead = await inbox_service.take_over(
            session, customer_id, user_id=UUID(principal["user_id"])
        )
    except inbox_service.InboxError as e:
        _raise(e)
    return OwnershipOut(lead_id=lead.id, needs_human=lead.needs_human)


@router.post("/{customer_id}/resume-agent", response_model=OwnershipOut)
async def resume_agent(
    customer_id: UUID,
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> OwnershipOut:
    try:
        lead = await inbox_service.resume_agent(
            session, customer_id, user_id=UUID(principal["user_id"])
        )
    except inbox_service.InboxError as e:
        _raise(e)
    return OwnershipOut(lead_id=lead.id, needs_human=lead.needs_human)
