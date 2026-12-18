"""Mitra's LangGraph: load_context → guard_input → retrieve → draft → guard_output → respond.

Nodes are plain async functions; the LLM is only called from `draft`. Routing is deterministic.
Any guard trip, invalid output or low confidence goes to `handoff`, which never stays silent:
it flags the lead, creates a human task and sends one short acknowledgement (injection attempts
excepted).
"""

from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict
from uuid import UUID

from langgraph.graph import END, START, StateGraph
from packages.llm import LLMError, LLMProvider
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import policy, summary
from app.agent.ack import handoff_ack, is_media_reason
from app.agent.prompts import DRAFT_SCHEMA, PROMPT_VERSION, system_prompt
from app.agent.tools import Toolbox, score_lead
from app.core.config import settings
from app.models import Conversation, Customer, Dealer, Lead, Message
from app.services.message_service import _is_opt_out


class DraftOut(BaseModel):
    intent: Literal[
        "greeting",
        "product_question",
        "visit_request",
        "price_or_discount",
        "delivery",
        "complaint",
        "other",
    ]
    reply: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(ge=0, le=1)
    model_interest: str | None = None
    buying_timeline: Literal["now", "month", "later", "unknown"] = "unknown"
    wants_visit: bool = False


class AgentState(TypedDict, total=False):
    message_id: str
    conversation_id: str
    text: str
    media_kind: str | None
    history: list[dict]
    summary: str | None
    summary_updated: bool
    lead_needs_human: bool
    kb_hits: list[dict]
    kb_top: float
    model: str
    draft: dict | None
    outcome: str
    reason: str | None
    intent: str | None
    lead_id: str | None
    tokens_in: Annotated[int, operator.add]
    tokens_out: Annotated[int, operator.add]
    cost_usd: Annotated[float, operator.add]
    trace: Annotated[list[str], operator.add]


def choose_model(kb_top: float) -> str:
    """Single routing point: strong model when retrieval is weak."""
    if kb_top < settings.agent_kb_low_confidence:
        return settings.agent_model_strong
    return settings.agent_model_cheap


def build_graph(
    *,
    session: AsyncSession,
    toolbox: Toolbox,
    llm: LLMProvider,
    dealer: Dealer,
    customer: Customer,
):
    async def load_context(state: AgentState) -> dict:
        lead = await session.scalar(
            select(Lead)
            .where(
                Lead.dealer_id == dealer.id,
                Lead.customer_id == customer.id,
                Lead.stage.notin_(("won", "lost")),
            )
            .order_by(Lead.created_at.desc())
            .limit(1)
        )
        text = (state.get("text") or "").strip()
        conversation = await session.get(Conversation, UUID(state["conversation_id"]))
        total = (
            await session.scalar(
                select(func.count())
                .select_from(Message)
                .where(Message.conversation_id == state["conversation_id"])
            )
            or 0
        )

        # Only pay for a summary on runs that can actually reach the draft. Guards,
        # opt-outs and human-owned chats would hand off (or stay silent) regardless.
        will_draft = (
            conversation is not None
            and bool(text)
            and customer.opted_out_at is None
            and not _is_opt_out(text)
            and not (lead and lead.needs_human)
            and policy.input_handoff_reason(text) is None
        )
        tokens_in = tokens_out = 0
        cost = 0.0
        summary_updated = False
        trace = ["load_context"]
        if will_draft:
            try:
                folded = await summary.refresh(
                    session, conversation=conversation, llm=llm, total=total
                )
            except (LLMError, ValueError):
                # A summary is an optimisation, never a reason to drop a reply.
                trace.append("summarize:failed")
            else:
                if folded is not None:
                    summary_updated = True
                    tokens_in += folded.tokens_in
                    tokens_out += folded.tokens_out
                    cost += folded.cost_usd
                    trace.append(f"summarize:{folded.summarized}")

        covered = (conversation.summary_message_count or 0) if conversation else 0
        rows = (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == state["conversation_id"])
                .order_by(Message.occurred_at.desc(), Message.id.desc())
                .limit(summary.history_limit(total=total, covered=covered))
            )
        ).all()
        history = [
            {
                "role": "user" if m.direction == "inbound" else "assistant",
                "content": m.content
                or m.transcript
                or (f"[{m.media_kind or 'media'} message]" if m.media_url else ""),
            }
            for m in reversed(rows)
        ]
        return {
            "history": history,
            "summary": conversation.summary if conversation else None,
            "summary_updated": summary_updated,
            "lead_needs_human": bool(lead and lead.needs_human),
            "lead_id": str(lead.id) if lead else None,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": cost,
            "trace": trace,
        }

    async def guard_input(state: AgentState) -> dict:
        text = (state.get("text") or "").strip()
        if customer.opted_out_at is not None or _is_opt_out(text):
            return {"outcome": "opted_out", "reason": "opted_out", "trace": ["guard_input:opt_out"]}
        if state.get("lead_needs_human"):
            return {
                "outcome": "skipped",
                "reason": "human_owned",
                "trace": ["guard_input:human_owned"],
            }
        if not text:
            media = state.get("media_kind")
            reason = f"media:{media}" if media else "non_text_message"
            return {
                "outcome": "handoff",
                "reason": reason,
                "trace": [f"guard_input:{reason}"],
            }
        reason = policy.input_handoff_reason(text)
        if reason:
            return {"outcome": "handoff", "reason": reason, "trace": [f"guard_input:{reason}"]}
        return {"trace": ["guard_input:ok"]}

    def after_guard_input(state: AgentState) -> Literal["retrieve", "handoff", "end"]:
        outcome = state.get("outcome")
        if outcome == "handoff":
            return "handoff"
        if outcome in ("opted_out", "skipped"):
            return "end"
        return "retrieve"

    async def retrieve(state: AgentState) -> dict:
        hits = await toolbox.retrieve_kb(state["text"])
        top = max((h["score"] for h in hits), default=0.0)
        return {
            "kb_hits": hits,
            "kb_top": top,
            "model": choose_model(top),
            "trace": ["retrieve"],
        }

    async def draft(state: AgentState) -> dict:
        system = system_prompt(
            dealer_name=dealer.name,
            language=customer.language or dealer.default_language,
            kb_snippets=[h["text"] for h in state.get("kb_hits", [])],
            summary=state.get("summary"),
        )
        tokens_in = tokens_out = 0
        cost = 0.0
        last_error = "llm_invalid_output"
        for attempt in (1, 2):  # structured output: retry once, then hand off
            try:
                res = await llm.complete_json(
                    model=state["model"],
                    system=system,
                    messages=state["history"],
                    schema=DRAFT_SCHEMA,
                )
            except LLMError as e:
                last_error = f"llm_error:{e}"
                continue
            tokens_in += res.tokens_in
            tokens_out += res.tokens_out
            cost += res.cost_usd
            try:
                parsed = DraftOut.model_validate(res.data)
            except ValidationError:
                last_error = "llm_invalid_output"
                continue
            return {
                "draft": parsed.model_dump(),
                "intent": parsed.intent,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "cost_usd": cost,
                "trace": [f"draft:ok:attempt{attempt}"],
            }
        return {
            "draft": None,
            "outcome": "handoff",
            "reason": last_error,
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": cost,
            "trace": ["draft:failed"],
        }

    async def guard_output(state: AgentState) -> dict:
        d = state["draft"]
        reason = policy.output_reason(d, min_confidence=settings.agent_min_confidence)
        if reason:
            return {"outcome": "handoff", "reason": reason, "trace": [f"guard_output:{reason}"]}
        return {"trace": ["guard_output:ok"]}

    def after_draft_or_guard(state: AgentState) -> Literal["handoff", "next"]:
        return "handoff" if state.get("outcome") == "handoff" else "next"

    async def respond(state: AgentState) -> dict:
        d = state["draft"]
        lead = await toolbox.ensure_lead()
        score = score_lead(
            wants_visit=d["wants_visit"],
            buying_timeline=d["buying_timeline"],
            current=lead.score,
        )
        await toolbox.update_lead(lead, model_interest=d["model_interest"], score=score)
        body = d["reply"]
        stock_block = await toolbox.suggest_stock(lead)
        if stock_block:
            body += stock_block
        await toolbox.send_message_intent(
            lead, body=body, idempotency_key=f"agent:{state['message_id']}"
        )
        return {"outcome": "replied", "lead_id": str(lead.id), "trace": ["respond"]}

    async def handoff(state: AgentState) -> dict:
        lead = await toolbox.ensure_lead()
        lead.needs_human = True
        await session.flush()
        reason = state.get("reason") or "unspecified"
        await toolbox.create_task(lead, reason=reason)
        await toolbox.notify_handoff(lead, reason=reason, message_id=state["message_id"])
        trace = ["handoff"]
        body = handoff_ack(reason, customer.language or dealer.default_language)
        if body is not None and customer.consent_whatsapp:
            await toolbox.send_message_intent(
                lead, body=body, idempotency_key=f"agent:{state['message_id']}"
            )
            trace.append("handoff:media_ack" if is_media_reason(reason) else "handoff:ack")
        return {"outcome": "handoff", "lead_id": str(lead.id), "trace": trace}

    g = StateGraph(AgentState)
    g.add_node("n_load_context", load_context)
    g.add_node("n_guard_input", guard_input)
    g.add_node("n_retrieve", retrieve)
    g.add_node("n_draft", draft)
    g.add_node("n_guard_output", guard_output)
    g.add_node("n_respond", respond)
    g.add_node("n_handoff", handoff)

    g.add_edge(START, "n_load_context")
    g.add_edge("n_load_context", "n_guard_input")
    g.add_conditional_edges(
        "n_guard_input",
        after_guard_input,
        {"retrieve": "n_retrieve", "handoff": "n_handoff", "end": END},
    )
    g.add_edge("n_retrieve", "n_draft")
    g.add_conditional_edges(
        "n_draft", after_draft_or_guard, {"handoff": "n_handoff", "next": "n_guard_output"}
    )
    g.add_conditional_edges(
        "n_guard_output", after_draft_or_guard, {"handoff": "n_handoff", "next": "n_respond"}
    )
    g.add_edge("n_respond", END)
    g.add_edge("n_handoff", END)
    return g.compile()


__all__ = ["PROMPT_VERSION", "AgentState", "DraftOut", "build_graph", "choose_model"]
