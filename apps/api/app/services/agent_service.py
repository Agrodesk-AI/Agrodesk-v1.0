"""Runs Mitra for one inbound message. One transaction: the AgentRun row, any lead/task
changes and the outbox reply commit together or not at all."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

from packages.llm import get_llm_provider
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import PROMPT_VERSION, build_graph
from app.agent.tools import Toolbox
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AgentRun, Conversation, Customer, Dealer, Message
from app.security.tenant import set_tenant_context


async def _record(session: AsyncSession, msg: Message, outcome: str, **fields) -> AgentRun:
    run = AgentRun(
        dealer_id=msg.dealer_id,
        trigger_message_id=msg.id,
        outcome=outcome,
        prompt_version=PROMPT_VERSION,
        **fields,
    )
    session.add(run)
    await session.flush()
    return run


async def run_for_message(message_id: UUID) -> dict:
    try:
        async with SessionLocal() as s, s.begin():
            return await _run(s, message_id)
    except IntegrityError:
        # Another worker claimed this message (unique trigger_message_id).
        return {"outcome": "duplicate"}


async def _run(s: AsyncSession, message_id: UUID) -> dict:
    await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
    msg = await s.scalar(select(Message).where(Message.id == message_id))
    if msg is None or msg.direction != "inbound":
        return {"outcome": "missing"}
    if await s.scalar(select(AgentRun.id).where(AgentRun.trigger_message_id == message_id)):
        return {"outcome": "duplicate"}

    # From here on, everything runs under the dealer's RLS context.
    await set_tenant_context(s, dealer_id=str(msg.dealer_id), is_platform_admin=False)
    dealer = await s.scalar(select(Dealer).where(Dealer.id == msg.dealer_id))
    conv = await s.scalar(select(Conversation).where(Conversation.id == msg.conversation_id))
    customer = await s.scalar(select(Customer).where(Customer.id == conv.customer_id))

    base = {"customer_id": customer.id}
    if not settings.agent_enabled or not dealer.agent_enabled:
        await _record(s, msg, "disabled", reason="kill_switch", **base)
        return {"outcome": "disabled"}

    newer = await s.scalar(
        select(Message.id)
        .where(
            Message.conversation_id == conv.id,
            Message.direction == "inbound",
            Message.occurred_at > msg.occurred_at,
        )
        .limit(1)
    )
    if newer is not None:  # the latest message answers with full history
        await _record(s, msg, "superseded", reason="newer_inbound", **base)
        return {"outcome": "superseded"}

    started = time.monotonic()
    toolbox = Toolbox(s, dealer=dealer, customer=customer)
    graph = build_graph(
        session=s, toolbox=toolbox, llm=get_llm_provider(), dealer=dealer, customer=customer
    )
    state = await graph.ainvoke(
        {
            "message_id": str(msg.id),
            "conversation_id": str(conv.id),
            "text": (msg.content or msg.transcript or "").strip(),
            "media_kind": msg.media_kind or ("unknown" if msg.media_url else None),
            "tokens_in": 0,
            "tokens_out": 0,
            "cost_usd": 0.0,
            "trace": [],
        }
    )
    await _record(
        s,
        msg,
        state.get("outcome") or "skipped",
        reason=state.get("reason"),
        intent=state.get("intent"),
        model=state.get("model"),
        lead_id=UUID(state["lead_id"]) if state.get("lead_id") else None,
        tokens_in=state.get("tokens_in", 0),
        tokens_out=state.get("tokens_out", 0),
        cost_usd=state.get("cost_usd", 0.0),
        latency_ms=int((time.monotonic() - started) * 1000),
        trace=state.get("trace", []),
        summary_updated=state.get("summary_updated", False),
        **base,
    )
    return {"outcome": state.get("outcome"), "reason": state.get("reason")}


async def sweep_unprocessed(limit: int = 50) -> dict:
    """Safety net for lost Celery dispatches: run any recent inbound message with no AgentRun."""
    now = datetime.now(UTC)
    async with SessionLocal() as s, s.begin():
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        ids = (
            await s.scalars(
                select(Message.id)
                .outerjoin(AgentRun, AgentRun.trigger_message_id == Message.id)
                .where(
                    Message.direction == "inbound",
                    AgentRun.id.is_(None),
                    Message.occurred_at < now - timedelta(seconds=30),
                    Message.occurred_at > now - timedelta(hours=1),
                )
                .order_by(Message.occurred_at.asc())
                .limit(limit)
            )
        ).all()
    results = [await run_for_message(i) for i in ids]
    return {"processed": len(results)}
