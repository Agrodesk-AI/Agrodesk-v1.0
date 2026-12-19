"""Nightly housekeeping + the owner's "needs attention" counts.

- expire_reservations: used stock reserved past `reserved_until` goes back to available; if the
  reserving customer has an open lead, a timeline note tells sales the hold lapsed.
- sweep_orphan_media: photo files with no stock_photos row (a request that wrote the file but
  rolled back) are deleted once older than a grace period; stale *.tmp files too. Rows whose file
  is missing are only counted (never auto-deleted: that's data, not litter).
- attention: small counts for the dashboard and the daily brief.
All jobs are idempotent: re-running them changes nothing the second time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import media
from app.core.db import SessionLocal
from app.models import (
    CustomerDue,
    Lead,
    LeadEvent,
    LeadStockLink,
    Message,
    OutboxItem,
    ServiceJob,
    StockPhoto,
    UsedStock,
)
from app.security.tenant import set_tenant_context
from app.services.service_job_service import today_ist

CLOSED_STAGES = ("won", "lost")
AGED_DAYS = 90
ORPHAN_GRACE = timedelta(hours=24)
TMP_GRACE = timedelta(hours=1)


# ---------------- reservations ----------------


async def expire_reservations(now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    today = today_ist(now)
    released = 0
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        rows = (
            await s.scalars(
                select(UsedStock)
                .where(UsedStock.status == "reserved", UsedStock.reserved_until < today)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for x in rows:
            customer_id, until = x.reserved_customer_id, x.reserved_until
            x.status = "available"
            x.reserved_customer_id = None
            x.reserved_until = None
            released += 1
            if customer_id is None:
                continue
            lead = await s.scalar(
                select(Lead)
                .where(
                    Lead.dealer_id == x.dealer_id,
                    Lead.customer_id == customer_id,
                    Lead.stage.notin_(CLOSED_STAGES),
                )
                .order_by(Lead.created_at.desc())
                .limit(1)
            )
            if lead is not None:
                s.add(
                    LeadEvent(
                        dealer_id=x.dealer_id,
                        lead_id=lead.id,
                        type="note",
                        payload={
                            "kind": "stock_reservation_lapsed",
                            "stock_id": str(x.id),
                            "stock": f"{x.brand} {x.model}",
                            "until": until.isoformat(),
                        },
                        actor_type="system",
                        occurred_at=now,
                    )
                )
    return {"released": released}


# ---------------- media ----------------


async def sweep_orphan_media(now: datetime | None = None) -> dict:
    now_ts = (now or datetime.now(UTC)).timestamp()
    storage = media.get_storage()
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        known = set((await s.scalars(select(StockPhoto.storage_key))).all())
        images = await s.execute(
            select(OutboxItem.dealer_id, OutboxItem.payload).where(
                OutboxItem.kind == "wa_image", OutboxItem.status == "pending"
            )
        )
        for dealer_id, payload in images:
            key = media.owned_key(payload.get("storage_key") or payload.get("image_url"), dealer_id)
            if key:
                known.add(key)
        messages = await s.execute(
            select(Message.dealer_id, Message.media_url).where(
                Message.direction == "outbound", Message.media_url.is_not(None)
            )
        )
        for dealer_id, url in messages:
            key = media.owned_key(url, dealer_id)
            if key:
                known.add(key)
    deleted = tmp_deleted = kept_young = 0
    seen: set[str] = set()
    for key, mtime, is_tmp in storage.list_keys():
        age = now_ts - mtime
        if is_tmp:
            if age > TMP_GRACE.total_seconds():
                storage.delete_tmp(key)
                tmp_deleted += 1
            continue
        seen.add(key)
        if key in known:
            continue
        if age < ORPHAN_GRACE.total_seconds():
            kept_young += 1  # may belong to an upload still in flight
            continue
        storage.delete(key)
        deleted += 1
    return {
        "deleted": deleted,
        "tmp_deleted": tmp_deleted,
        "kept_young": kept_young,
        "missing_files": len(known - seen),
    }


# ---------------- attention counts ----------------


@dataclass
class Attention:
    handoffs: int
    aged_stock: int
    stock_opens_24h: int
    jobs_ready: int
    dues_overdue: int
    dues_overdue_amount: Decimal


async def attention(s: AsyncSession, dealer_id: UUID, now: datetime) -> Attention:
    """Counts under the caller's RLS context (dealer_id filters are belt-and-braces)."""
    today: date = today_ist(now)
    handoffs = await s.scalar(
        select(func.count(func.distinct(Lead.customer_id))).where(
            Lead.dealer_id == dealer_id,
            Lead.needs_human.is_(True),
            Lead.stage.notin_(CLOSED_STAGES),
        )
    )
    aged = await s.scalar(
        select(func.count())
        .select_from(UsedStock)
        .where(
            UsedStock.dealer_id == dealer_id,
            UsedStock.status.in_(("available", "reserved")),
            UsedStock.acquired_on <= today - timedelta(days=AGED_DAYS),
        )
    )
    opens = await s.scalar(
        select(func.count())
        .select_from(LeadStockLink)
        .where(
            LeadStockLink.dealer_id == dealer_id,
            LeadStockLink.last_viewed_at >= now - timedelta(hours=24),
        )
    )
    ready = await s.scalar(
        select(func.count())
        .select_from(ServiceJob)
        .where(
            ServiceJob.dealer_id == dealer_id,
            ServiceJob.status == "ready",
        )
    )
    n_due, amt_due = (
        await s.execute(
            select(func.count(), func.coalesce(func.sum(CustomerDue.balance), 0)).where(
                CustomerDue.dealer_id == dealer_id,
                CustomerDue.status == "open",
                CustomerDue.due_on < today,
            )
        )
    ).one()
    return Attention(
        handoffs=handoffs or 0,
        aged_stock=aged or 0,
        stock_opens_24h=opens or 0,
        jobs_ready=ready or 0,
        dues_overdue=n_due or 0,
        dues_overdue_amount=Decimal(amt_due),
    )
