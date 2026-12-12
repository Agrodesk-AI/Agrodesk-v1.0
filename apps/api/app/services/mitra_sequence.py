"""Mitra M3: proactive WhatsApp messages (first reply + silent-lead nudges).

Per lead, counted from its *anchor* (the later of lead creation and the
customer's last message; a customer reply starts a fresh episode):

  first_reply  a new lead that didn't come in over WhatsApp, at most 24 h old
               (or within its first 2 business hours, so a Saturday-night lead
               still gets it on Monday morning), that we may message (Facebook
               lead or consent_whatsapp; never a CSV import), not yet messaged
  followup_1   24 h of silence after the last message either way
  followup_2   48 h of silence after followup_1
  hand-off     48 h of silence after followup_2, or the 5-day window ran out:
               needs_human + a task for the owner, and Mitra stops

Hard cap: at most 3 sequence messages per lead in any 5 days. Every message is
an approved template (we are usually outside the 24 h session window) and goes
out only during the dealer's business hours; a hand-off task made after hours
is due at the next opening.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import add_business_hours
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import Conversation, Customer, Dealer, Lead, Message, OutboxItem
from app.security.tenant import set_tenant_context
from app.services import mitra_lifecycle, outbox_service
from app.services.agent_service import hand_off

log = logging.getLogger(__name__)

SEQUENCE_STAGES = ("new", "contacted", "qualified")
STEPS = ("first_reply", "followup_1", "followup_2")
MAX_IN_WINDOW = 3
FIRST_REPLY_SOURCES = {"facebook"}


def first_reply_eligible(lead: Lead, customer: Customer) -> bool:
    if lead.source == "whatsapp" or lead.created_via == "csv":
        return False
    return lead.source in FIRST_REPLY_SOURCES or bool(customer.consent_whatsapp)


def next_step(
    now: datetime,
    *,
    first_reply_until: datetime,
    anchor: datetime,
    last_activity_at: datetime | None,
    last_message_inbound: bool,
    any_outbound_since_anchor: bool,
    sent_since_anchor: list[str],
    sent_in_window: int,
    eligible_first_reply: bool,
) -> str | None:
    """Pure decision: 'first_reply' | 'followup_1' | 'followup_2' | 'handoff' | None."""
    if last_message_inbound:
        return None  # the customer is waiting: a normal Mitra run answers that
    window = timedelta(days=settings.mitra_sequence_window_days)
    capped = sent_in_window >= MAX_IN_WINDOW

    if not any_outbound_since_anchor:
        fresh = now <= first_reply_until
        if eligible_first_reply and fresh and not capped and "first_reply" not in sent_since_anchor:
            return "first_reply"
        return None  # nothing to follow up on

    if now - anchor > window:
        return "handoff" if sent_since_anchor else None
    gap = now - last_activity_at if last_activity_at else timedelta(0)
    if "followup_2" in sent_since_anchor:
        return "handoff" if gap >= timedelta(hours=settings.mitra_handoff_after_hours) else None
    if capped:
        if gap >= timedelta(hours=settings.mitra_handoff_after_hours):
            return "handoff"
        return None
    if "followup_1" in sent_since_anchor:
        if gap >= timedelta(hours=settings.mitra_followup_2_after_hours):
            return "followup_2"
        return None
    if gap >= timedelta(hours=settings.mitra_followup_1_after_hours):
        return "followup_1"
    return None


def _template(step: str) -> str:
    return {
        "first_reply": settings.mitra_template_first_reply,
        "followup_1": settings.mitra_template_followup_1,
        "followup_2": settings.mitra_template_followup_2,
    }[step]


def _is_open(now: datetime, dealer: Dealer) -> bool:
    return add_business_hours(now, 0, dealer.business_hours) <= now + timedelta(seconds=1)


def _queued_at(row: OutboxItem) -> datetime:
    """The sequence's own clock for a row (set at enqueue)."""
    raw = row.payload.get("queued_at")
    return datetime.fromisoformat(raw) if raw else row.created_at


async def _seq_rows(session: AsyncSession, lead_id: UUID, since: datetime) -> list[OutboxItem]:
    rows = (
        await session.scalars(
            select(OutboxItem).where(
                OutboxItem.lead_id == lead_id,
                OutboxItem.payload["agent"].astext == "mitra",
                OutboxItem.payload.has_key("seq_step"),
            )
        )
    ).all()
    return sorted((r for r in rows if _queued_at(r) >= since), key=_queued_at)


async def _step_lead(
    session: AsyncSession, dealer: Dealer, lead: Lead, now: datetime, is_open: bool
) -> str | None:
    customer = await session.get(Customer, lead.customer_id)
    conv = await session.scalar(
        select(Conversation).where(
            Conversation.dealer_id == lead.dealer_id,
            Conversation.customer_id == lead.customer_id,
            Conversation.channel == "whatsapp",
        )
    )
    anchor = lead.created_at
    if conv is not None and conv.last_customer_message_at is not None:
        anchor = max(anchor, conv.last_customer_message_at)

    last_msg = None
    any_outbound = False
    if conv is not None:
        last_msg = await session.scalar(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.occurred_at.desc())
            .limit(1)
        )
        any_outbound = bool(
            await session.scalar(
                select(func.count())
                .select_from(Message)
                .where(
                    Message.conversation_id == conv.id,
                    Message.direction == "outbound",
                    Message.occurred_at >= anchor,
                )
            )
        )
    window_start = now - timedelta(days=settings.mitra_sequence_window_days)
    recent = await _seq_rows(session, lead.id, min(anchor, window_start))
    since_anchor = [r for r in recent if _queued_at(r) >= anchor]
    in_window = [r for r in recent if _queued_at(r) >= window_start]
    # A queued nudge counts as activity even before the sender delivers it.
    activity = [t for t in (last_msg.occurred_at if last_msg else None,) if t]
    activity += [_queued_at(r) for r in since_anchor]
    any_outbound = any_outbound or bool(since_anchor)

    step = next_step(
        now,
        first_reply_until=max(
            lead.created_at + timedelta(hours=settings.mitra_first_reply_max_age_hours),
            add_business_hours(lead.created_at, 2, dealer.business_hours),
        ),
        anchor=anchor,
        last_activity_at=max(activity) if activity else None,
        last_message_inbound=last_msg is not None and last_msg.direction == "inbound",
        any_outbound_since_anchor=any_outbound,
        sent_since_anchor=[r.payload["seq_step"] for r in since_anchor],
        sent_in_window=len(in_window),
        eligible_first_reply=first_reply_eligible(lead, customer),
    )
    if step is None:
        return None
    if step == "handoff":
        await hand_off(
            session,
            None,
            lead,
            reason="silent_lead",
            detail=f"no reply after {len(since_anchor)} automated message(s)",
            now=now,
        )
        return step
    if not is_open:
        return None  # proactive messages only in business hours; retry next tick
    await outbox_service.enqueue(
        session,
        dealer_id=lead.dealer_id,
        customer_id=customer.id,
        lead_id=lead.id,
        kind="wa_template",
        payload={
            "template_name": _template(step),
            "template_vars": {"customer_name": customer.name, "dealer_name": dealer.name},
            "template_language": customer.language,
            "from_phone": dealer.whatsapp_number or "",
            "to_phone": customer.phone,
            "agent": "mitra",
            "seq_step": step,
            "queued_at": now.isoformat(),
        },
        idempotency_key=f"mitra:seq:{lead.id}:{int(anchor.timestamp())}:{step}",
    )
    mitra_lifecycle.mark_contacted(session, lead, why=f"mitra_{step}")
    return step


async def _run_dealer(dealer_id: UUID, now: datetime) -> dict[str, int]:
    counts: dict[str, int] = {}
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=str(dealer_id), is_platform_admin=False)
        dealer = await session.get(Dealer, dealer_id)
        is_open = _is_open(now, dealer)
        horizon = now - timedelta(days=settings.mitra_sequence_window_days + 3)
        leads = (
            await session.scalars(
                select(Lead)
                .join(Customer, Customer.id == Lead.customer_id)
                .outerjoin(
                    Conversation,
                    (Conversation.customer_id == Lead.customer_id)
                    & (Conversation.dealer_id == Lead.dealer_id)
                    & (Conversation.channel == "whatsapp"),
                )
                .where(
                    Lead.stage.in_(SEQUENCE_STAGES),
                    Lead.needs_human.is_(False),
                    Customer.opted_out_at.is_(None),
                    func.greatest(
                        Lead.created_at,
                        func.coalesce(Conversation.last_customer_message_at, Lead.created_at),
                    )
                    >= horizon,
                )
                .order_by(Lead.created_at)
            )
        ).all()
        for lead in leads:
            try:
                async with session.begin_nested():
                    step = await _step_lead(session, dealer, lead, now, is_open)
            except Exception:  # noqa: BLE001 — one bad lead must not stop the rest
                log.exception("mitra.sequence.failed lead_id=%s", lead.id)
                step = "error"
            if step:
                counts[step] = counts.get(step, 0) + 1
    return counts


async def run_sequences(now: datetime | None = None) -> dict[str, int]:
    if not (settings.mitra_enabled and settings.mitra_sequence_enabled):
        return {}
    now = now or datetime.now(UTC)
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        dealer_ids = (
            await session.scalars(select(Dealer.id).where(Dealer.agent_enabled.is_(True)))
        ).all()
    totals: dict[str, int] = {}
    for dealer_id in dealer_ids:
        for k, v in (await _run_dealer(dealer_id, now)).items():
            totals[k] = totals.get(k, 0) + v
    return totals
