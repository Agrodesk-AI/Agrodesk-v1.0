"""Runs Riva for one inbound message. One transaction: the AgentRun row, any lead/task
changes and the outbox reply commit together or not at all."""

from __future__ import annotations

import logging
import time
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from packages.llm import get_llm_provider
from packages.observability import TraceEvent, get_tracer
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.graph import PROMPT_VERSION, build_graph
from app.agent.tools import Toolbox
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import AgentRun, Conversation, Customer, Dealer, Message
from app.security.tenant import set_tenant_context
from app.services import usage_ledger

log = logging.getLogger("services.agent_service")


def _usage_month() -> date:
    return datetime.now(UTC).date().replace(day=1)


async def reset_monthly_token_usage() -> None:
    month = _usage_month()
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        await session.execute(
            update(Dealer)
            .where(or_(Dealer.token_usage_month.is_(None), Dealer.token_usage_month < month))
            .values(tokens_used_this_month=0, token_usage_month=month)
        )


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


async def _trace(run: AgentRun) -> None:
    """Send one trace to the configured tracer; failures are swallowed (AGT-07)."""
    try:
        await get_tracer().trace_agent_run(
            TraceEvent(
                name="riva.agent_run",
                dealer_id=str(run.dealer_id),
                customer_id=str(run.customer_id) if run.customer_id else None,
                prompt_version=run.prompt_version,
                environment=settings.env,
                model=run.model,
                outcome=run.outcome,
                reason=run.reason,
                intent=run.intent,
                tokens_in=run.tokens_in,
                tokens_out=run.tokens_out,
                cost_usd=run.cost_usd,
                latency_ms=run.latency_ms,
                trace=list(run.trace or []),
                trace_id=str(run.id),
            )
        )
    except Exception:  # pragma: no cover - defensive, tracer already catches its own errors
        log.warning("agent trace failed", exc_info=True)


async def run_for_message(message_id: UUID) -> dict:
    async with SessionLocal() as s, s.begin():
        return await _run(s, message_id)


async def _run(s: AsyncSession, message_id: UUID) -> dict:
    await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
    msg = await s.scalar(select(Message).where(Message.id == message_id))
    if msg is None or msg.direction != "inbound":
        return {"outcome": "missing"}
    # Serialize budget checks and charges for this dealer. Dealer writes use platform RLS.
    dealer = (
        await s.scalars(
            select(Dealer).where(Dealer.id == msg.dealer_id).with_for_update(key_share=True)
        )
    ).one()
    await set_tenant_context(s, dealer_id=str(msg.dealer_id), is_platform_admin=False)
    if await s.scalar(select(AgentRun.id).where(AgentRun.trigger_message_id == message_id)):
        return {"outcome": "duplicate"}

    conv = (
        await s.scalars(select(Conversation).where(Conversation.id == msg.conversation_id))
    ).one()
    customer = (await s.scalars(select(Customer).where(Customer.id == conv.customer_id))).one()

    base = {"customer_id": customer.id}
    if not settings.agent_enabled or not dealer.agent_enabled:
        await _trace(await _record(s, msg, "disabled", reason="kill_switch", **base))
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
        await _trace(await _record(s, msg, "superseded", reason="newer_inbound", **base))
        return {"outcome": "superseded"}

    month = _usage_month()
    used = dealer.tokens_used_this_month if dealer.token_usage_month == month else 0
    if dealer.token_budget_monthly is not None and used >= dealer.token_budget_monthly:
        await _trace(
            await _record(s, msg, "budget_exceeded", reason="monthly_token_budget", **base)
        )
        return {"outcome": "budget_exceeded"}

    ledger, allowed = await usage_ledger.check_usage(s, dealer.id, "agent_tokens", month=month)
    if not allowed:
        await _trace(
            await _record(s, msg, "budget_exceeded", reason="monthly_token_budget", **base)
        )
        return {"outcome": "budget_exceeded"}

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
    run = await _record(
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
    await _trace(run)
    tokens = run.tokens_in + run.tokens_out
    if tokens:
        usage_ledger.record_usage(ledger, tokens)
        await s.flush()
        await set_tenant_context(s, dealer_id=None, is_platform_admin=True)
        dealer.tokens_used_this_month = used + tokens
        dealer.token_usage_month = month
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
