"""Mitra, the dealer-side WhatsApp lead agent (design §3.4).

    load_context -> guard_input -> understand -> qualify -> route
        route: hand off | retrieve_kb -> draft_answer -> guard_output -> reply

- Nodes are plain Python. The LLM is called only in `understand` and `draft_answer`,
  always for a schema-checked object (retried once if invalid).
- Guards are code (guards.py). A trip or any hand-off sends a fixed holding text
  (texts.py), never LLM text, and flags the lead for a person.
- `dealer_id` is in state, set by the worker. Tools (`retrieve_kb`) come in through
  the run config and are already bound to that dealer's tenant session; nothing the
  model writes can change which dealer's data is read.
- The worker owns the DB: it builds the state, then writes the outbox row, lead
  facts and agent_runs from the returned state.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from packages.agents.mitra import guards, prompts, texts
from packages.agents.mitra.prompts import PROMPT_VERSION
from packages.agents.mitra.schemas import Draft, Understanding
from packages.channels.llm import (
    LLMError,
    LLMInvalidOutput,
    LLMProvider,
    LLMRefusal,
    LLMResult,
    LLMUnavailable,
    Tier,
)

HISTORY_TURNS = 20
HANDOFF_INTENTS = ("price", "discount", "delivery", "complaint")
QUALIFY_FIELDS = ("model_interest", "village", "purchase_timeline", "finance_needed")

Outcome = Literal["noop", "replied", "handoff"]


class Turn(TypedDict):
    role: Literal["user", "assistant"]
    content: str


class MitraState(TypedDict, total=False):
    # set by the worker
    dealer_id: str
    dealer_name: str
    lead_id: str | None
    conversation_id: str
    customer_language: str
    lead_stage: str | None
    summary: str | None
    history: list[Turn]
    facts: dict  # lead.qualification so far
    # set by nodes
    latest: str
    understanding: dict | None
    language: str
    documents: list[dict]
    outcome: Outcome
    reply: str | None
    handoff_reason: str | None
    guard_trips: list[dict]
    llm_calls: list[dict]
    trace: list[str]


@dataclass
class MitraDeps:
    llm: LLMProvider
    retrieve_kb: Callable[[str], Awaitable[list[dict]]]
    min_confidence: float = 0.6
    kb_low_score: float = 0.35
    kb_k: int = 4


def _deps(config: RunnableConfig) -> MitraDeps:
    return config["configurable"]["deps"]


def _t(state: MitraState, node: str) -> list[str]:
    return [*state.get("trace", []), node]


def _handoff(state: MitraState, node: str, reason: str, *, language: str | None = None) -> dict:
    lang = language or state.get("language") or state.get("customer_language")
    return {
        "outcome": "handoff",
        "handoff_reason": reason,
        "reply": texts.holding_text(reason, lang),
        "trace": _t(state, node),
    }


def _transcript(history: list[Turn]) -> str:
    who = {"user": "Customer", "assistant": "Dealer"}
    return "\n".join(f"{who[t['role']]}: {t['content']}" for t in history)


async def _call(
    state: MitraState, llm: LLMProvider, *, schema, system: str, user: str, tier: Tier
) -> tuple[LLMResult, list[dict]]:
    """One schema-checked call, retried once on invalid output. Usage is logged
    per attempt so agent_runs carries the real cost."""
    calls = list(state.get("llm_calls", []))
    last: LLMError | None = None
    for _ in range(2):
        try:
            res = await llm.generate_structured(
                system=system,
                messages=[{"role": "user", "content": user}],
                schema=schema,
                tier=tier,
                max_tokens=2048,
            )
        except LLMInvalidOutput as e:
            last = e
            calls.append({"schema": schema.__name__, "tier": tier, "error": str(e)})
            continue
        calls.append(
            {
                "schema": schema.__name__,
                "tier": tier,
                "model": res.model,
                "tokens_in": res.usage.input_tokens + res.usage.cache_read_tokens,
                "tokens_out": res.usage.output_tokens,
                "cost_usd": str(res.cost_usd),
                "latency_ms": res.latency_ms,
                "fallback": res.served_by_fallback,
            }
        )
        return res, calls
    assert last is not None
    last.calls = calls  # type: ignore[attr-defined]
    raise last


def _llm_error_handoff(state: MitraState, node: str, e: LLMError) -> dict:
    reason = (
        "llm_unavailable"
        if isinstance(e, LLMUnavailable)
        else "llm_refusal"
        if isinstance(e, LLMRefusal)
        else "llm_invalid_output"
    )
    out = _handoff(state, node, reason)
    out["llm_calls"] = getattr(e, "calls", state.get("llm_calls", []))
    return out


# ------------------------------------------------------------------ nodes


def load_context(state: MitraState) -> dict:
    if not state.get("dealer_id"):
        raise ValueError("dealer_id missing from graph state")
    history = (state.get("history") or [])[-HISTORY_TURNS:]
    # The customer's messages since the dealer's last reply.
    latest: list[str] = []
    for turn in reversed(history):
        if turn["role"] != "user":
            break
        latest.insert(0, turn["content"])
    return {
        "history": history,
        "latest": "\n".join(latest).strip(),
        "language": state.get("customer_language") or "mr",
        "facts": state.get("facts") or {},
        "guard_trips": state.get("guard_trips", []),
        "llm_calls": state.get("llm_calls", []),
        "trace": _t(state, "load_context"),
    }


def guard_input(state: MitraState) -> dict:
    latest = state.get("latest", "")
    if not latest:  # dealer already replied since, or nothing new
        return {"outcome": "noop", "reply": None, "trace": _t(state, "guard_input")}
    if latest.replace("[media]", "").strip() == "":
        return _handoff(state, "guard_input", "media_only")  # voice notes: STT comes later
    trip = guards.check_input(latest)
    if trip is not None:
        out = _handoff(state, "guard_input", f"input_{trip.rule}")
        out["guard_trips"] = [*state.get("guard_trips", []), trip.as_dict()]
        return out
    if len(latest) > guards.MAX_INPUT_CHARS:
        return {"latest": latest[: guards.MAX_INPUT_CHARS], "trace": _t(state, "guard_input")}
    return {"trace": _t(state, "guard_input")}


async def understand(state: MitraState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    user = prompts.UNDERSTAND_USER.format(
        dealer_name=state.get("dealer_name", ""),
        known_facts=json.dumps(state.get("facts", {}), ensure_ascii=False),
        summary=state.get("summary") or "(none)",
        conversation=_transcript(state["history"]),
    )
    try:
        res, calls = await _call(
            state,
            deps.llm,
            schema=Understanding,
            system=prompts.UNDERSTAND_SYSTEM,
            user=user,
            tier="default",
        )
    except LLMError as e:
        return _llm_error_handoff(state, "understand", e)
    u: Understanding = res.parsed
    language = u.language if u.language in texts.LANGS else state.get("language")
    return {
        "understanding": u.model_dump(),
        "language": language,
        "llm_calls": calls,
        "trace": _t(state, "understand"),
    }


def qualify(state: MitraState) -> dict:
    """Merge newly stated facts into what we already know. Never erase a known fact."""
    facts = dict(state.get("facts", {}))
    new = (state.get("understanding") or {}).get("facts", {})
    for k, v in new.items():
        if v is not None and v != "unknown":
            facts[k] = v
    return {"facts": facts, "trace": _t(state, "qualify")}


def route_after_understand(state: MitraState) -> str:
    if state.get("outcome") in ("handoff", "noop"):
        return "end"
    return "qualify"


def decide(state: MitraState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    u = state["understanding"]
    intents = [u["intent"], *u.get("secondary_intents", [])]
    for intent in HANDOFF_INTENTS:
        if intent in intents:
            return _handoff(state, "decide", intent)
    if u.get("wants_human"):
        return _handoff(state, "decide", "customer_asked_for_human")
    if u["confidence"] < deps.min_confidence:
        return _handoff(state, "decide", "low_confidence")
    return {"trace": _t(state, "decide")}


def route_after_decide(state: MitraState) -> str:
    return "end" if state.get("outcome") == "handoff" else "retrieve_kb"


async def retrieve_kb(state: MitraState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    query = (state["understanding"].get("search_query") or state["latest"]).strip()
    docs = await deps.retrieve_kb(query) if query else []
    return {"documents": docs[: deps.kb_k], "trace": _t(state, "retrieve_kb")}


async def draft_answer(state: MitraState, config: RunnableConfig) -> dict:
    deps = _deps(config)
    docs = state.get("documents", [])
    lang = state.get("language") or "mr"
    missing = [f for f in QUALIFY_FIELDS if state.get("facts", {}).get(f) in (None, "unknown")]
    top = max((d.get("score", 0) for d in docs), default=0)
    tier: Tier = (
        "strong"
        if state["understanding"]["intent"] == "product_question" and top < deps.kb_low_score
        else "default"
    )
    system = prompts.DRAFT_SYSTEM.format(
        dealer_name=state.get("dealer_name", "the dealer"),
        language_name=prompts.LANGUAGE_NAMES.get(lang, "Marathi"),
        missing_fields=", ".join(missing) if missing else "none",
        honorific=prompts.HONORIFICS.get(lang, "ji"),
    )
    documents = (
        "\n".join(
            f'<document id="{d["chunk_id"]}" title="{d.get("title", "")}">{d["text"]}</document>'
            for d in docs
        )
        or "(no matching documents)"
    )
    user = prompts.DRAFT_USER.format(
        known_facts=json.dumps(state.get("facts", {}), ensure_ascii=False),
        documents=documents,
        summary=state.get("summary") or "(none)",
        conversation=_transcript(state["history"]),
    )
    try:
        res, calls = await _call(state, deps.llm, schema=Draft, system=system, user=user, tier=tier)
    except LLMError as e:
        return _llm_error_handoff(state, "draft_answer", e)
    d: Draft = res.parsed
    if d.confidence < deps.min_confidence or not d.reply.strip():
        out = _handoff(state, "draft_answer", "low_confidence")
        out["llm_calls"] = calls
        return out
    return {"reply": d.reply.strip(), "llm_calls": calls, "trace": _t(state, "draft_answer")}


def guard_output(state: MitraState) -> dict:
    if state.get("outcome") == "handoff":
        return {"trace": _t(state, "guard_output")}
    trip = guards.check_output(state.get("reply") or "")
    if trip is not None:
        out = _handoff(state, "guard_output", f"output_{trip.rule}")
        out["guard_trips"] = [*state.get("guard_trips", []), trip.as_dict()]
        return out
    return {"outcome": "replied", "trace": _t(state, "guard_output")}


def route_after_guard_input(state: MitraState) -> str:
    return "end" if state.get("outcome") in ("handoff", "noop") else "understand"


def build_graph():
    g = StateGraph(MitraState)
    g.add_node("load_context", load_context)
    g.add_node("guard_input", guard_input)
    g.add_node("understand", understand)
    g.add_node("qualify", qualify)
    g.add_node("decide", decide)
    g.add_node("retrieve_kb", retrieve_kb)
    g.add_node("draft_answer", draft_answer)
    g.add_node("guard_output", guard_output)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "guard_input")
    g.add_conditional_edges(
        "guard_input", route_after_guard_input, {"end": END, "understand": "understand"}
    )
    g.add_conditional_edges(
        "understand", route_after_understand, {"end": END, "qualify": "qualify"}
    )
    g.add_edge("qualify", "decide")
    g.add_conditional_edges(
        "decide", route_after_decide, {"end": END, "retrieve_kb": "retrieve_kb"}
    )
    g.add_edge("retrieve_kb", "draft_answer")
    g.add_edge("draft_answer", "guard_output")
    g.add_edge("guard_output", END)
    return g.compile()


_graph = None


async def run_graph(state: MitraState, deps: MitraDeps) -> MitraState:
    global _graph
    if _graph is None:
        _graph = build_graph()
    return await _graph.ainvoke(state, config={"configurable": {"deps": deps}})


def usage_totals(state: MitraState) -> dict[str, Any]:
    calls = [c for c in state.get("llm_calls", []) if "model" in c]
    return {
        "model": calls[-1]["model"] if calls else None,
        "tokens_in": sum(c["tokens_in"] for c in calls) if calls else None,
        "tokens_out": sum(c["tokens_out"] for c in calls) if calls else None,
        "cost_usd": sum((Decimal(c["cost_usd"]) for c in calls), Decimal("0")) if calls else None,
    }


__all__ = ["PROMPT_VERSION", "MitraDeps", "MitraState", "build_graph", "run_graph", "usage_totals"]
