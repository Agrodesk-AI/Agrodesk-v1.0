import asyncio
import logging
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, WebSocket
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.websockets import WebSocketDisconnect, WebSocketState

from app.core import media, pubsub
from app.deps.auth import require_role
from app.deps.db import get_session_tenant
from app.models import Customer
from app.schemas.inbox import (
    AssignIn,
    InboxSummaryOut,
    OwnershipOut,
    ReplyIn,
    ReplyOut,
    TemplateReplyIn,
    ThreadOut,
    ThreadSummaryOut,
)
from app.schemas.media import MediaUploadIn, MediaUploadOut
from app.security.jwt import KIND_STAFF, decode_token
from app.services import inbox_service, media_upload

logger = logging.getLogger(__name__)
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
    await pubsub.notify_inbox(principal["dealer_id"])
    return ReplyOut(outbox_id=row.id, status=row.status)


@router.post("/{customer_id}/reply-media/upload", response_model=MediaUploadOut | None)
async def prepare_reply_media(
    customer_id: UUID,
    body: MediaUploadIn,
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> MediaUploadOut | None:
    customer = await session.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(404, "not_found")
    return media_upload.prepare(
        body.size,
        dealer=str(customer.dealer_id),
        actor=str(principal["user_id"]),
        target=f"inbox:{customer_id}",
    )


@router.post("/{customer_id}/reply-media", response_model=ReplyOut, status_code=201)
async def reply_media(
    customer_id: UUID,
    file: UploadFile | None = File(None),
    ticket: str | None = Form(None),
    caption: str = Form(""),
    client_key: str = Form(...),
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> ReplyOut:
    """Send a photo to a customer's WhatsApp thread."""
    raw, _ = await media_upload.read(
        file,
        ticket,
        dealer=str(principal["dealer_id"]),
        actor=str(principal["user_id"]),
        target=f"inbox:{customer_id}",
    )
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
    await pubsub.notify_inbox(principal["dealer_id"])
    return ReplyOut(outbox_id=row.id, status=row.status)


@router.post("/{customer_id}/reply-template", response_model=ReplyOut, status_code=201)
async def reply_template(
    customer_id: UUID,
    body: TemplateReplyIn,
    principal: dict = Depends(staff),
    session: AsyncSession = Depends(get_session_tenant),
) -> ReplyOut:
    """Send a template message to reach a customer outside the 24h window."""
    try:
        row = await inbox_service.reply_template(
            session,
            customer_id,
            user_id=UUID(principal["user_id"]),
            body=body.body.strip(),
            client_key=body.client_key,
        )
    except inbox_service.InboxError as e:
        _raise(e)
    await pubsub.notify_inbox(principal["dealer_id"])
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
    await pubsub.notify_inbox(principal["dealer_id"])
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
    await pubsub.notify_inbox(principal["dealer_id"])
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
    await pubsub.notify_inbox(principal["dealer_id"])
    return OwnershipOut(lead_id=lead.id, needs_human=lead.needs_human)


# ---------------------------------------------------------------------------
# WebSocket — real-time inbox push (replaces 15-30s polling)
# ---------------------------------------------------------------------------


@router.websocket("/ws")
async def inbox_ws(ws: WebSocket, token: str = Query(...)) -> None:
    """Stream inbox refresh signals to connected staff browsers."""
    try:
        payload = decode_token(token)
    except ValueError:
        await ws.close(code=4001, reason="invalid_token")
        return
    if payload.get("type") != "access" or payload.get("kind", KIND_STAFF) != KIND_STAFF:
        await ws.close(code=4003, reason="forbidden")
        return
    dealer_id = payload.get("dealer_id")
    if not dealer_id:
        await ws.close(code=4003, reason="no_dealer")
        return

    await ws.accept()
    channel = pubsub.inbox_channel(dealer_id)
    try:
        async with pubsub.subscribe(channel) as queue:
            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=30)
                    await ws.send_text(msg)
                except TimeoutError:
                    # keepalive ping every 30s
                    if ws.client_state == WebSocketState.CONNECTED:
                        await ws.send_text("ping")
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("inbox ws closed", exc_info=True)
