"""Mitra's LangGraph: load_context → guard_input → retrieve → draft → guard_output → respond.

Nodes are plain async functions; the LLM is only called from `draft`. Routing is deterministic.
Any guard trip, invalid output or low confidence goes to `handoff`, which never stays silent:
it flags the lead and creates a human task.
"""

from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from packages.llm import LLMError, LLMProvider
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent import guards
from app.agent.prompts import DRAFT_SCHEMA, PROMPT_VERSION, system_prompt
from app.agent.tools import Toolbox, score_lead
from app.core.config import settings
from app.models import Customer, Dealer, Lead, Message
from app.services.message_service import _is_opt_out

ESCALATE_INTENTS = {"price_or_discount", "delivery", "complaint"}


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
    history: list[dict]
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
        rows = (
            await session.scalars(
                select(Message)
                .where(Message.conversation_id == state["conversation_id"])
                .order_by(Message.occurred_at.desc())
                .limit(settings.agent_history_turns)
            )
        ).all()
        history = [
            {
                "role": "user" if m.direction == "inbound" else "assistant",
                "content": m.content or m.transcript or "",
            }
            for m in reversed(rows)
        ]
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
        return {
            "history": history,
            "lead_needs_human": bool(lead and lead.needs_human),
            "lead_id": str(lead.id) if lead else None,
            "trace": ["load_context"],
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
            return {
                "outcome": "handoff",
                "reason": "non_text_message",
                "trace": ["guard_input:non_text"],
            }
        reason = guards.injection_reason(text) or guards.escalation_reason(text)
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
        if d["intent"] in ESCALATE_INTENTS:
            reason = f"intent:{d['intent']}"
        elif d["confidence"] < settings.agent_min_confidence:
            reason = "low_confidence"
        else:
            reason = guards.output_violation(d["reply"])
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
        await toolbox.notify_handoff(
            lead, reason=reason, message_id=state["message_id"]
        )
        return {"outcome": "handoff", "lead_id": str(lead.id), "trace": ["handoff"]}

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
