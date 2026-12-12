"""Mitra agent runs (E8 M1): queue a run when a WhatsApp message arrives, and
execute queued runs on the `agents` Celery queue.

Flow (design §2.2 / §3.3):
  webhook tx: record message -> ensure an open lead (source='whatsapp')
              -> upsert ONE queued agent_runs row per conversation
  worker:     claim a queued run (short tx, SKIP LOCKED) -> run the graph in
              the dealer's tenant context -> write outcome / cost / trace.
A run that fails is never silent: the lead gets needs_human=true, an
'agent_handoff' task for its owner and a timeline note (design §3.7).
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID

from packages.agents.mitra import PROMPT_VERSION, MitraDeps, run_graph, usage_totals
from packages.agents.mitra.summary import summarize
from packages.channels.llm import get_llm_provider
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.business_hours import add_business_hours
from app.core.config import settings
from app.core.db import SessionLocal
from app.models import (
    AgentRun,
    Conversation,
    Customer,
    Dealer,
    Lead,
    LeadEvent,
    Message,
    Task,
    User,
)
from app.security.tenant import set_tenant_context
from app.services import kb_service, mitra_lifecycle, outbox_service
from app.services.lead_service import OPEN_STAGES, _upsert_task_for_next_action

log = logging.getLogger(__name__)

HISTORY_LIMIT = 20  # fallback when the summary can't be updated
SUMMARY_TRIGGER = 16  # unsummarised messages before we fold older ones in
SUMMARY_KEEP = 6  # recent messages always sent verbatim
SUMMARY_SCAN = 200
STALE_RUNNING_AFTER = timedelta(minutes=10)


# ---------------------------------------------------------------- inbound side


async def _dealer_owner_id(session: AsyncSession, dealer_id: UUID) -> UUID | None:
    return await session.scalar(
        select(User.id)
        .where(User.dealer_id == dealer_id, User.role == "owner")
        .order_by(User.created_at)
        .limit(1)
    )


async def ensure_open_lead(
    session: AsyncSession, dealer: Dealer, customer: Customer, msg: Message
) -> Lead:
    """Latest open lead for this customer, or a new 'whatsapp' lead with a human
    follow-up task a few business minutes out (design §2.2)."""
    lead = await session.scalar(
        select(Lead)
        .where(
            Lead.dealer_id == dealer.id,
            Lead.customer_id == customer.id,
            Lead.stage.in_(OPEN_STAGES),
        )
        .order_by(Lead.created_at.desc())
        .limit(1)
    )
    if lead is not None:
        return lead

    owner_id = await _dealer_owner_id(session, dealer.id)
    lead = Lead(
        dealer_id=dealer.id,
        customer_id=customer.id,
        source="whatsapp",
        stage="new",
        owner_user_id=owner_id,
        next_action_at=add_business_hours(
            datetime.now(UTC), settings.mitra_human_followup_minutes / 60, dealer.business_hours
        ),
        created_via="whatsapp",
    )
    session.add(lead)
    await session.flush()
    session.add(
        LeadEvent(
            dealer_id=dealer.id,
            lead_id=lead.id,
            type="created",
            payload={
                "source": "whatsapp",
                "customer_id": str(customer.id),
                "message_id": str(msg.id),
                "owner_user_id": str(owner_id) if owner_id else None,
            },
            actor_type="system",
            occurred_at=datetime.now(UTC),
        )
    )
    await _upsert_task_for_next_action(session, lead)
    await session.flush()
    return lead


async def on_inbound_message(
    session: AsyncSession, dealer: Dealer, msg: Message
) -> AgentRun | None:
    """Call inside the webhook transaction, in the dealer's tenant context.
    Returns the queued run, or None when Mitra must stay quiet."""
    conv = await session.scalar(select(Conversation).where(Conversation.id == msg.conversation_id))
    customer = await session.scalar(select(Customer).where(Customer.id == conv.customer_id))
    if customer.opted_out_at is not None:
        return None

    lead = await ensure_open_lead(session, dealer, customer, msg)

    if not settings.mitra_enabled or not dealer.agent_enabled or lead.needs_human:
        return None

    stmt = (
        pg_insert(AgentRun)
        .values(
            dealer_id=dealer.id,
            lead_id=lead.id,
            conversation_id=conv.id,
            trigger_message_id=msg.id,
            agent="mitra",
            status="queued",
        )
        .on_conflict_do_update(
            index_elements=["conversation_id"],
            index_where=text("status = 'queued'"),
            set_={"trigger_message_id": msg.id, "lead_id": lead.id, "updated_at": func.now()},
        )
        .returning(AgentRun.id)
    )
    run_id = (await session.execute(stmt)).scalar_one()
    return await session.get(AgentRun, run_id)


# ----------------------------------------------------------------- worker side


async def _claim_next() -> UUID | None:
    """Short tx: move the oldest queued run to 'running' so a new inbound
    message can queue the next run without waiting for this one."""
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        run = await session.scalar(
            select(AgentRun)
            .where(AgentRun.status == "queued")
            .order_by(AgentRun.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if run is None:
            return None
        run.status = "running"
        run.attempts += 1
        run.started_at = datetime.now(UTC)
        return run.id


def _turn(m: Message) -> dict:
    text = m.content or m.transcript or ("[media]" if m.media_url else "")
    if m.template_name and not text:
        text = f"[template:{m.template_name}]"
    return {"role": "user" if m.direction == "inbound" else "assistant", "content": text}


async def _messages_after(
    session: AsyncSession, conversation_id: UUID, after: datetime | None
) -> list[Message]:
    """Oldest first; the newest SUMMARY_SCAN messages after `after`."""
    q = select(Message).where(Message.conversation_id == conversation_id)
    if after is not None:
        q = q.where(Message.occurred_at > after)
    rows = (await session.scalars(q.order_by(Message.occurred_at.desc()).limit(SUMMARY_SCAN))).all()
    return list(reversed(rows))


async def _context(session: AsyncSession, conv: Conversation, llm) -> tuple[list[dict], list[dict]]:
    """Rolling summary (design §3.4). Returns (history turns, llm_call records).

    Messages after `summary_upto` are sent verbatim until there are more than
    SUMMARY_TRIGGER of them; then all but the last SUMMARY_KEEP (and never the
    customer's unanswered burst) are folded into `conv.summary`. If the summary
    call fails, fall back to the last HISTORY_LIMIT messages."""
    rows = await _messages_after(session, conv.id, conv.summary_upto)
    if len(rows) <= SUMMARY_TRIGGER:
        return [_turn(m) for m in rows], []
    burst = 0
    for m in reversed(rows):
        if m.direction != "inbound":
            break
        burst += 1
    keep = max(SUMMARY_KEEP, burst)
    if keep >= len(rows):
        return [_turn(m) for m in rows[-max(HISTORY_LIMIT, burst) :]], []
    old, recent = rows[:-keep], rows[-keep:]
    new_summary, call = await summarize(
        llm, previous=conv.summary, turns=[_turn(m) for m in old]
    )
    if new_summary is None:
        return [_turn(m) for m in rows[-HISTORY_LIMIT:]], [call]
    conv.summary = new_summary
    conv.summary_upto = old[-1].occurred_at
    return [_turn(m) for m in recent], [call]


async def hand_off(
    session: AsyncSession,
    run: AgentRun | None,
    lead: Lead | None,
    *,
    reason: str,
    detail: str = "",
    agent: str = "mitra",
    now: datetime | None = None,
) -> None:
    """Never silent (design §3.7): flag the lead, task its owner, note the timeline.

    `run` is None when no agent run is involved (e.g. the silent-lead sequence).
    After hours the task is due at the dealer's next opening, not in the night."""
    if run is not None:
        run.outcome = "handoff"
        run.trace = {**(run.trace or {}), "handoff_reason": reason}
        agent = run.agent
    if lead is None:
        return
    now = now or datetime.now(UTC)
    dealer = await session.get(Dealer, lead.dealer_id)
    due = add_business_hours(now, 0, dealer.business_hours if dealer else None)
    lead.needs_human = True
    if lead.owner_user_id is not None:
        session.add(
            Task(
                dealer_id=lead.dealer_id,
                lead_id=lead.id,
                user_id=lead.owner_user_id,
                due_at=due,
                type="agent_handoff",
            )
        )
    session.add(
        LeadEvent(
            dealer_id=lead.dealer_id,
            lead_id=lead.id,
            type="note",
            payload={
                "kind": "agent_handoff",
                "agent": agent,
                "run_id": str(run.id) if run is not None else None,
                "reason": reason,
                "detail": detail[:500],
            },
            actor_type="agent",
            occurred_at=now,
        )
    )


async def _skip_reason(session: AsyncSession, run: AgentRun, lead: Lead | None) -> str | None:
    if not settings.mitra_enabled:
        return "mitra_disabled"
    dealer = await session.get(Dealer, run.dealer_id)
    if dealer is None or not dealer.agent_enabled:
        return "dealer_agent_disabled"
    conv = await session.get(Conversation, run.conversation_id)
    customer = await session.get(Customer, conv.customer_id) if conv else None
    if customer is None or customer.opted_out_at is not None:
        return "opted_out"
    if lead is None or lead.stage not in OPEN_STAGES:
        return "no_open_lead"
    if lead.needs_human:
        return "needs_human"
    return None


async def execute_run(run_id: UUID) -> str:
    """Run one claimed run in its dealer's tenant context. Returns the final status."""
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        dealer_id = await session.scalar(select(AgentRun.dealer_id).where(AgentRun.id == run_id))
        # From here on, only this dealer's rows are visible (RLS).
        await set_tenant_context(session, dealer_id=str(dealer_id), is_platform_admin=False)
        run = await session.get(AgentRun, run_id)
        lead = await session.get(Lead, run.lead_id) if run.lead_id else None
        run.prompt_version = PROMPT_VERSION
        started = time.monotonic()

        skip = await _skip_reason(session, run, lead)
        if skip is not None:
            run.status, run.outcome = "skipped", skip
        else:
            try:
                async with session.begin_nested():
                    await _run_mitra(session, run, lead)
            except Exception as e:  # noqa: BLE001 — every failure becomes a human hand-off
                log.exception("mitra.run.failed run_id=%s", run_id)
                run.status = "failed"
                run.error = f"{type(e).__name__}: {e}"[:2000]
                await hand_off(session, run, lead, reason="agent_error", detail=run.error)

        run.latency_ms = int((time.monotonic() - started) * 1000)
        run.finished_at = datetime.now(UTC)
        return run.status


KB_K = 4


def _kb_tool(session: AsyncSession):
    """`retrieve_kb` bound to this run's tenant session: RLS limits it to the
    dealer's own documents plus the shared catalogue, whatever the query says."""

    async def retrieve(query: str) -> list[dict]:
        try:
            async with session.begin_nested():
                return await kb_service.search(session, query=query, k=KB_K)
        except Exception:  # noqa: BLE001 — no documents is a safe answer
            log.exception("mitra.retrieve_kb.failed")
            return []

    return retrieve


async def _run_mitra(session: AsyncSession, run: AgentRun, lead: Lead) -> None:
    dealer = await session.get(Dealer, run.dealer_id)
    conv = await session.get(Conversation, run.conversation_id)
    customer = await session.get(Customer, conv.customer_id)
    llm = get_llm_provider()
    history, summary_calls = await _context(session, conv, llm)
    deps = MitraDeps(
        llm=llm,
        retrieve_kb=_kb_tool(session),
        min_confidence=settings.mitra_min_confidence,
        kb_low_score=settings.mitra_kb_low_score,
        kb_k=KB_K,
    )
    result = await run_graph(
        {
            "dealer_id": str(run.dealer_id),
            "dealer_name": dealer.name,
            "lead_id": str(lead.id),
            "conversation_id": str(conv.id),
            "customer_language": customer.language,
            "lead_stage": lead.stage,
            "summary": conv.summary,
            "history": history,
            "facts": dict(lead.qualification or {}),
            "llm_calls": summary_calls,
            "trace": [],
        },
        deps,
    )

    usage = usage_totals(result)
    run.model = usage["model"]
    run.tokens_in = usage["tokens_in"]
    run.tokens_out = usage["tokens_out"]
    run.cost_usd = usage["cost_usd"]
    run.guard_trips = result.get("guard_trips", [])
    u = result.get("understanding") or {}
    run.trace = {
        "nodes": result.get("trace", []),
        "intent": u.get("intent"),
        "intent_confidence": u.get("confidence"),
        "language": result.get("language"),
        "kb_chunks": [d["chunk_id"] for d in result.get("documents", [])],
        "llm_calls": result.get("llm_calls", []),
        "summarised": any("model" in c for c in summary_calls),
    }

    # Facts: merge (the graph never erases one); fill model_interest if staff haven't.
    facts = result.get("facts") or {}
    if facts and facts != (lead.qualification or {}):
        lead.qualification = facts
        if not lead.model_interest and facts.get("model_interest"):
            lead.model_interest = str(facts["model_interest"])[:200]

    outcome = result.get("outcome", "noop")
    reply = result.get("reply")
    if reply and outcome in ("replied", "handoff"):
        await outbox_service.enqueue(
            session,
            dealer_id=run.dealer_id,
            customer_id=customer.id,
            lead_id=lead.id,
            kind="wa_session",  # the customer just wrote, so we're inside the 24 h window
            payload={
                "body": reply,
                "from_phone": dealer.whatsapp_number or "",
                "to_phone": customer.phone,
                "agent_run_id": str(run.id),
                "agent": "mitra",
            },
            idempotency_key=f"mitra:{run.id}",
        )
        contacted = mitra_lifecycle.mark_contacted(session, lead)
    else:
        contacted = False
    changed = {"stage": "contacted"} if contacted else {}
    changed.update(mitra_lifecycle.apply_facts(session, lead, lead.qualification or {}))
    if changed:
        run.trace = {**run.trace, "lead_changes": changed}
    if outcome == "handoff":
        run.status = "handoff"
        await hand_off(session, run, lead, reason=result.get("handoff_reason") or "agent")
    else:
        run.status, run.outcome = "succeeded", outcome


async def _fail_stale_running() -> int:
    """A worker that died mid-run leaves 'running' rows behind: hand them off."""
    cutoff = datetime.now(UTC) - STALE_RUNNING_AFTER
    n = 0
    async with SessionLocal() as session, session.begin():
        await set_tenant_context(session, dealer_id=None, is_platform_admin=True)
        stale = (
            await session.scalars(
                select(AgentRun)
                .where(AgentRun.status == "running", AgentRun.started_at < cutoff)
                .with_for_update(skip_locked=True)
            )
        ).all()
        for run in stale:
            lead = await session.get(Lead, run.lead_id) if run.lead_id else None
            run.status = "failed"
            run.error = "stale_running"
            run.finished_at = datetime.now(UTC)
            await hand_off(session, run, lead, reason="agent_error", detail="stale_running")
            n += 1
    return n


async def process_pending(limit: int | None = None) -> dict:
    counts: dict[str, int] = {"stale": await _fail_stale_running()}
    for _ in range(limit or settings.mitra_run_batch):
        run_id = await _claim_next()
        if run_id is None:
            break
        status = await execute_run(run_id)
        counts[status] = counts.get(status, 0) + 1
    return counts
