"""Outbox pattern. Writers call enqueue() inside their own transaction;
process_pending() runs on a Celery beat tick, dispatches to the WhatsApp
provider, handles retries, dead-letters after N attempts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from packages.channels.whatsapp import OptOutError, ProviderError, get_provider
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Conversation, Customer, LeadEvent, Message, OutboxItem, User
from app.security.tenant import set_tenant_context
from app.services import usage_ledger

RETRY_DELAYS_SEC = [60, 300, 900, 3600, 14400, 86400]


class NotInSessionWindow(Exception):
    pass


async def enqueue(
    session: AsyncSession,
    *,
    dealer_id: UUID,
    customer_id: UUID,
    kind: str,
    payload: dict,
    idempotency_key: str,
    lead_id: UUID | None = None,
) -> OutboxItem:
    now = datetime.now(UTC)
    row = OutboxItem(
        dealer_id=dealer_id,
        customer_id=customer_id,
        lead_id=lead_id,
        kind=kind,
        payload=payload,
        idempotency_key=idempotency_key,
        next_attempt_at=now,
    )
    session.add(row)
    await session.flush()
    return row


async def enqueue_to_user(
    session: AsyncSession,
    *,
    dealer_id: UUID,
    user_id: UUID,
    template_name: str,
    template_vars: dict,
    idempotency_key: str,
    from_phone: str = "",
) -> OutboxItem | None:
    """Template message to a staff user (e.g. the owner's brief). Returns None if
    the idempotency key was already used, so re-running a job never double-sends."""
    exists_ = await session.scalar(
        select(OutboxItem.id).where(OutboxItem.idempotency_key == idempotency_key)
    )
    if exists_ is not None:
        return None
    row = OutboxItem(
        dealer_id=dealer_id,
        recipient_user_id=user_id,
        kind="wa_template",
        payload={
            "template_name": template_name,
            "template_vars": template_vars,
            "from_phone": from_phone,
        },
        idempotency_key=idempotency_key,
        next_attempt_at=datetime.now(UTC),
    )
    session.add(row)
    await session.flush()
    return row


def _send_vars(payload: dict) -> dict:
    """Template variables plus the language. Some writers store `language` beside
    template_vars, others inside it; the provider expects it inside."""
    variables = dict(payload.get("template_vars", {}))
    if payload.get("language"):
        variables.setdefault("language", payload["language"])
    return variables


async def _dispatch_to_user(session: AsyncSession, row: OutboxItem) -> None:
    """Staff messages are templates only and never touch customer conversations."""
    user = await session.get(User, row.recipient_user_id)
    if user is None or not user.active:
        row.status = "rejected"
        row.last_error = "recipient_inactive"
        return
    if row.kind != "wa_template":
        row.status = "rejected"
        row.last_error = f"staff_kind_not_allowed:{row.kind}"
        return
    try:
        res = await get_provider().send_template(
            to_phone=user.phone,
            from_phone=row.payload.get("from_phone", ""),
            template_name=row.payload["template_name"],
            template_vars=_send_vars(row.payload),
            idempotency_key=row.idempotency_key,
        )
    except OptOutError:
        row.status = "rejected"
        row.last_error = "opted_out_at_provider"
        return
    except ProviderError as e:
        if not e.retryable:
            row.status = "rejected"
            row.last_error = str(e)
            return
        raise
    row.payload = {**row.payload, "provider_message_id": res.provider_message_id}
    row.status = "sent"
    row.last_error = None


async def _dispatch_one(session: AsyncSession, row: OutboxItem) -> None:
    if row.recipient_user_id is not None:
        await _dispatch_to_user(session, row)
        return
    provider = get_provider()

    customer = await session.scalar(
        select(Customer).where(Customer.id == row.customer_id, Customer.dealer_id == row.dealer_id)
    )
    if customer is None:
        row.status = "rejected"
        row.last_error = "customer_missing"
        return
    if customer.opted_out_at is not None:
        row.status = "rejected"
        row.last_error = "opted_out"
        return

    conv = await session.scalar(
        select(Conversation).where(
            Conversation.dealer_id == row.dealer_id,
            Conversation.customer_id == row.customer_id,
            Conversation.channel == "whatsapp",
        )
    )
    now = datetime.now(UTC)
    if row.payload.get("dada_stock_id"):
        from app.services.dada_service import delivery_rejection

        rejection = await delivery_rejection(session, row, customer, now)
        if rejection:
            row.status = "rejected"
            row.last_error = rejection
            return

    within_window = (
        conv is not None
        and conv.last_customer_message_at is not None
        and (now - conv.last_customer_message_at)
        < timedelta(hours=settings.whatsapp_session_window_hours)
    )

    from_phone = row.payload.get("from_phone", "")
    to_phone = row.payload.get("to_phone", customer.phone)

    try:
        if row.kind == "wa_session":
            if not within_window:
                row.status = "rejected"
                row.last_error = "outside_session_window"
                return
            res = await provider.send_session(
                to_phone=to_phone,
                from_phone=from_phone,
                body=row.payload["body"],
                idempotency_key=row.idempotency_key,
            )
            content = row.payload["body"]
            media_url = None
            template_name = None
            template_vars = None
        elif row.kind == "wa_image":
            # Image message — requires 24h session window
            if not within_window:
                row.status = "rejected"
                row.last_error = "outside_session_window"
                return
            image = media.refreshed_url(
                row.payload.get("storage_key") or row.payload["image_url"], row.dealer_id
            )
            if image is None:
                row.status = "rejected"
                row.last_error = "image_missing"
                return
            res = await provider.send_image(
                to_phone=to_phone,
                from_phone=from_phone,
                image_url=image,
                caption=row.payload.get("caption", ""),
                idempotency_key=row.idempotency_key,
            )
            content = row.payload.get("caption") or None
            media_url = row.payload.get("storage_key") or image
            template_name = None
            template_vars = None
        elif row.kind == "wa_template":
            res = await provider.send_template(
                to_phone=to_phone,
                from_phone=from_phone,
                template_name=row.payload["template_name"],
                template_vars=_send_vars(row.payload),
                idempotency_key=row.idempotency_key,
            )
            content = None
            media_url = None
            template_name = row.payload["template_name"]
            template_vars = row.payload.get("template_vars", {})
        else:
            row.status = "rejected"
            row.last_error = f"unknown_kind:{row.kind}"
            return
    except OptOutError:
        row.status = "rejected"
        row.last_error = "opted_out_at_provider"
        return
    except ProviderError as e:
        if not e.retryable:
            row.status = "rejected"
            row.last_error = str(e)
            return
        raise

    if conv is None:
        conv = Conversation(
            dealer_id=row.dealer_id,
            customer_id=row.customer_id,
            channel="whatsapp",
            last_message_at=now,
        )
        session.add(conv)
        await session.flush()
    else:
        conv.last_message_at = now

    msg = Message(
        dealer_id=row.dealer_id,
        conversation_id=conv.id,
        direction="outbound",
        content=content,
        media_url=media_url,
        media_kind="image" if row.kind == "wa_image" else None,
        template_name=template_name,
        template_vars=template_vars,
        status="sent",
        provider_message_id=res.provider_message_id,
        idempotency_key=row.idempotency_key,
        occurred_at=now,
    )
    session.add(msg)
    await session.flush()

    row.status = "sent"
    row.message_id = msg.id
    row.last_error = None


async def process_pending(now: datetime | None = None, limit: int = 100) -> dict:
    now = now or datetime.now(UTC)
    sent = failed = rejected = retried = 0
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        pending_ids = (
            await s.scalars(
                select(OutboxItem.id)
                .where(OutboxItem.status == "pending", OutboxItem.next_attempt_at <= now)
                .order_by(OutboxItem.next_attempt_at.asc())
                .limit(limit)
            )
        ).all()
    # One transaction per delivery keeps each metric lock local to one message.
    for row_id in pending_ids:
        async with SessionLocal() as s, s.begin():
            await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
            row = await s.scalar(
                select(OutboxItem)
                .where(
                    OutboxItem.id == row_id,
                    OutboxItem.status == "pending",
                    OutboxItem.next_attempt_at <= now,
                )
                .with_for_update(skip_locked=True)
            )
            if row is None:
                continue
            try:
                ledger = None
                if row.kind in ("wa_session", "wa_image", "wa_template"):
                    ledger, allowed = await usage_ledger.check_usage(
                        s, row.dealer_id, "wa_messages"
                    )
                    if not allowed:
                        row.status = "rejected"
                        row.last_error = "whatsapp_usage_hard_limit"
                        rejected += 1
                        continue
                await _dispatch_one(s, row)
            except ProviderError as e:
                row.attempts += 1
                row.last_error = str(e)
                if row.attempts >= settings.outbox_max_attempts:
                    row.status = "failed"
                    if row.lead_id is not None:
                        s.add(
                            LeadEvent(
                                dealer_id=row.dealer_id,
                                lead_id=row.lead_id,
                                type="note",
                                payload={
                                    "kind": "message_dead_letter",
                                    "outbox_id": str(row.id),
                                    "last_error": row.last_error,
                                },
                                actor_type="system",
                                occurred_at=now,
                            )
                        )
                    failed += 1
                else:
                    delay_sec = RETRY_DELAYS_SEC[min(row.attempts, len(RETRY_DELAYS_SEC)) - 1]
                    row.next_attempt_at = now + timedelta(seconds=delay_sec)
                    retried += 1
                continue
            except Exception as e:
                # Unexpected error — treat as retryable.
                row.attempts += 1
                row.last_error = f"error:{type(e).__name__}:{e}"
                if row.attempts >= settings.outbox_max_attempts:
                    row.status = "failed"
                    failed += 1
                else:
                    delay_sec = RETRY_DELAYS_SEC[min(row.attempts, len(RETRY_DELAYS_SEC)) - 1]
                    row.next_attempt_at = now + timedelta(seconds=delay_sec)
                    retried += 1
                continue

            if row.status == "sent":
                if ledger is not None:
                    usage_ledger.record_usage(ledger, 1)
                sent += 1
            elif row.status == "rejected":
                rejected += 1
    return {"sent": sent, "rejected": rejected, "retried": retried, "failed": failed}
