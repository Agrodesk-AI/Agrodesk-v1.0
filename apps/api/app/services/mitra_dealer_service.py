"""Mitra M4: what dealer staff see and control (design §3.4, §3.7).

  * conversation(): the WhatsApp thread on a lead, each outbound message tagged
    with who sent it (Mitra reply, Mitra sequence, or staff)
  * runs(): Mitra's runs on a lead, for the "Why this reply?" panel
  * take_over() / hand_back(): a person pauses Mitra on a lead, or gives it back
  * set_enabled(): the owner switches Mitra on or off for the whole dealership
  * metrics(): reply time, hand-off and guard-trip rates, cost

Everything runs in the caller's tenant session, so RLS keeps it to one dealer.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AgentRun,
    Conversation,
    Dealer,
    KbChunk,
    KbDocument,
    Lead,
    LeadEvent,
    Message,
    OutboxItem,
    Task,
)
from app.security.tenant import set_tenant_context
from app.services.lead_service import OPEN_STAGES, _routing_responded


def _sender(msg: Message) -> tuple[str, UUID | None]:
    """('customer' | 'mitra' | 'mitra_sequence' | 'staff', agent_run_id)."""
    if msg.direction == "inbound":
        return "customer", None
    key = msg.idempotency_key or ""
    if key.startswith("mitra:seq:"):
        return "mitra_sequence", None
    if key.startswith("mitra:"):
        try:
            return "mitra", UUID(key.removeprefix("mitra:"))
        except ValueError:
            return "mitra", None
    return "staff", None


async def _conversation_for(session: AsyncSession, lead: Lead) -> Conversation | None:
    return await session.scalar(
        select(Conversation).where(
            Conversation.dealer_id == lead.dealer_id,
            Conversation.customer_id == lead.customer_id,
            Conversation.channel == "whatsapp",
        )
    )


async def conversation(session: AsyncSession, lead: Lead, limit: int = 200) -> dict:
    conv = await _conversation_for(session, lead)
    messages: list[dict] = []
    if conv is not None:
        rows = (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == conv.id)
                .order_by(Message.occurred_at.desc())
                .limit(limit)
            )
        ).all()
        for m in reversed(rows):
            sender, run_id = _sender(m)
            messages.append(
                {
                    "id": m.id,
                    "direction": m.direction,
                    "sender": sender,
                    "agent_run_id": run_id,
                    "content": m.content or m.transcript,
                    "media_url": m.media_url,
                    "template_name": m.template_name,
                    "status": m.status,
                    "occurred_at": m.occurred_at,
                }
            )
    return {
        "conversation_id": conv.id if conv else None,
        "summary": conv.summary if conv else None,
        "needs_human": lead.needs_human,
        "messages": messages,
    }


async def runs(session: AsyncSession, lead: Lead, limit: int = 50) -> list[dict]:
    rows = (
        await session.scalars(
            select(AgentRun)
            .where(AgentRun.lead_id == lead.id)
            .order_by(AgentRun.created_at.desc())
            .limit(limit)
        )
    ).all()
    chunk_ids: set[UUID] = set()
    for r in rows:
        for c in (r.trace or {}).get("kb_chunks", []) or []:
            try:
                chunk_ids.add(UUID(str(c)))
            except ValueError:
                pass
    titles: dict[UUID, tuple[UUID, str]] = {}
    if chunk_ids:
        for chunk_id, doc_id, title in await session.execute(
            select(KbChunk.id, KbDocument.id, KbDocument.title)
            .join(KbDocument, KbDocument.id == KbChunk.document_id)
            .where(KbChunk.id.in_(chunk_ids))
        ):
            titles[chunk_id] = (doc_id, title)

    out = []
    for r in rows:
        trace = r.trace or {}
        docs: dict[UUID, str] = {}
        for c in trace.get("kb_chunks", []) or []:
            try:
                hit = titles.get(UUID(str(c)))
            except ValueError:
                hit = None
            if hit:
                docs[hit[0]] = hit[1]
        out.append(
            {
                "id": r.id,
                "status": r.status,
                "outcome": r.outcome,
                "created_at": r.created_at,
                "finished_at": r.finished_at,
                "trigger_message_id": r.trigger_message_id,
                "intent": trace.get("intent"),
                "intent_confidence": trace.get("intent_confidence"),
                "language": trace.get("language"),
                "handoff_reason": trace.get("handoff_reason"),
                "lead_changes": trace.get("lead_changes") or {},
                "summarised": bool(trace.get("summarised")),
                "documents": [{"id": k, "title": v} for k, v in docs.items()],
                "guard_trips": r.guard_trips or [],
                "model": r.model,
                "prompt_version": r.prompt_version,
                "tokens_in": r.tokens_in,
                "tokens_out": r.tokens_out,
                "cost_usd": r.cost_usd,
                "latency_ms": r.latency_ms,
                "error": r.error,
            }
        )
    return out


def _note(lead: Lead, kind: str, user_id: UUID, **extra) -> LeadEvent:
    return LeadEvent(
        dealer_id=lead.dealer_id,
        lead_id=lead.id,
        type="note",
        payload={"kind": kind, "agent": "mitra", **extra},
        actor_type="user",
        actor_id=user_id,
        occurred_at=datetime.now(UTC),
    )


async def take_over(session: AsyncSession, lead: Lead, user_id: UUID) -> dict:
    """A person takes the conversation: Mitra stops, and nothing it queued goes out."""
    now = datetime.now(UTC)
    lead.needs_human = True
    skipped = await session.execute(
        update(AgentRun)
        .where(AgentRun.lead_id == lead.id, AgentRun.status == "queued")
        .values(status="skipped", outcome="taken_over", finished_at=now)
    )
    cancelled = await session.execute(
        update(OutboxItem)
        .where(
            OutboxItem.lead_id == lead.id,
            OutboxItem.status == "pending",
            OutboxItem.payload["agent"].astext == "mitra",
        )
        .values(status="rejected", last_error="taken_over")
    )
    session.add(_note(lead, "agent_paused", user_id))
    await session.flush()
    await _routing_responded(session, lead)
    return {"runs_skipped": skipped.rowcount, "messages_cancelled": cancelled.rowcount}


async def hand_back(session: AsyncSession, lead: Lead, user_id: UUID) -> dict:
    """Give the lead back to Mitra; its open hand-off tasks are closed."""
    now = datetime.now(UTC)
    lead.needs_human = False
    closed = await session.execute(
        update(Task)
        .where(Task.lead_id == lead.id, Task.type == "agent_handoff", Task.status == "pending")
        .values(status="done", completed_at=now)
    )
    session.add(_note(lead, "agent_resumed", user_id))
    await session.flush()
    return {"tasks_closed": closed.rowcount}


async def get_enabled(session: AsyncSession, dealer_id: UUID) -> bool:
    return bool(await session.scalar(select(Dealer.agent_enabled).where(Dealer.id == dealer_id)))


async def set_enabled(session: AsyncSession, dealer_id: UUID, enabled: bool) -> bool:
    """Dealers are writable only in platform-admin context (RLS, migration 0001).
    The owner check is in the router; this lifts the context for one UPDATE that
    is pinned to the caller's own dealer id, then restores the tenant context."""
    await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
    try:
        await session.execute(
            update(Dealer).where(Dealer.id == dealer_id).values(agent_enabled=enabled)
        )
    finally:
        await set_tenant_context(session, dealer_id=str(dealer_id), is_platform_admin=False)
    return enabled


def _pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 1)


async def metrics(session: AsyncSession, dealer_id: UUID, days: int = 7) -> dict:
    since = datetime.now(UTC) - timedelta(days=days)
    rows = (
        await session.execute(
            select(AgentRun, Message.occurred_at)
            .outerjoin(Message, Message.id == AgentRun.trigger_message_id)
            .where(AgentRun.dealer_id == dealer_id, AgentRun.created_at >= since)
        )
    ).all()
    by_status: dict[str, int] = {}
    reasons: dict[str, int] = {}
    reply_secs: list[float] = []
    guard_runs = 0
    cost = 0.0
    for run, trigger_at in rows:
        by_status[run.status] = by_status.get(run.status, 0) + 1
        if run.guard_trips:
            guard_runs += 1
        if run.cost_usd is not None:
            cost += float(run.cost_usd)
        reason = (run.trace or {}).get("handoff_reason")
        if run.status in ("handoff", "failed") and reason:
            reasons[reason] = reasons.get(reason, 0) + 1
        if run.status in ("succeeded", "handoff") and run.finished_at and trigger_at:
            reply_secs.append((run.finished_at - trigger_at).total_seconds())
    worked = sum(v for k, v in by_status.items() if k in ("succeeded", "handoff", "failed"))

    seq = dict(
        (
            await session.execute(
                select(OutboxItem.payload["seq_step"].astext, func.count())
                .where(
                    OutboxItem.dealer_id == dealer_id,
                    OutboxItem.created_at >= since,
                    OutboxItem.payload.has_key("seq_step"),
                )
                .group_by(text("1"))
            )
        ).all()
    )
    silent = await session.scalar(
        select(func.count())
        .select_from(LeadEvent)
        .where(
            LeadEvent.dealer_id == dealer_id,
            LeadEvent.occurred_at >= since,
            LeadEvent.payload["kind"].astext == "agent_handoff",
            LeadEvent.payload["reason"].astext == "silent_lead",
        )
    )
    if silent:
        reasons["silent_lead"] = silent
    waiting = await session.scalar(
        select(func.count())
        .select_from(Lead)
        .where(
            Lead.dealer_id == dealer_id,
            Lead.needs_human.is_(True),
            Lead.stage.in_(OPEN_STAGES),
        )
    )
    return {
        "days": days,
        "runs": sum(by_status.values()),
        "by_status": by_status,
        "reply_seconds_p50": _pct(reply_secs, 0.5),
        "reply_seconds_p90": _pct(reply_secs, 0.9),
        "handoff_rate": round(by_status.get("handoff", 0) / worked, 3) if worked else None,
        "guard_trip_rate": round(guard_runs / worked, 3) if worked else None,
        "failed_rate": round(by_status.get("failed", 0) / worked, 3) if worked else None,
        "handoff_reasons": reasons,
        "sequence_messages": seq,
        "leads_waiting_for_human": waiting or 0,
        "cost_usd": round(cost, 4),
    }
