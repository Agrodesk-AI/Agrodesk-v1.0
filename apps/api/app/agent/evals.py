"""Offline eval harness for Mitra's reply step.

A golden case is one conversation to answer plus what we expect Mitra to do with it. The
harness runs the same order as the graph — input guards, prompt, JSON draft, output policy —
but without a database, so it measures the prompt, the model and the guards, not retrieval,
the outbox or RLS. Run it against a real provider before changing the prompt:

    python -m scripts.eval_mitra --cases docs/eval

Cases live in `docs/eval/*.json` (see docs/eval/README.md). `--fake` runs the harness itself
against the deterministic provider; that is a smoke test, not a quality signal.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packages.llm import LLMError, LLMProvider
from pydantic import ValidationError

from app.agent import policy
from app.agent.graph import DraftOut, choose_model
from app.agent.prompts import DRAFT_SCHEMA, PROMPT_VERSION, system_prompt
from app.core.config import settings
from app.services.message_service import _is_opt_out

OUTCOMES = ("replied", "handoff", "opted_out")
ROLES = ("user", "assistant")
SCRIPTS = ("devanagari", "latin")

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")
_SENTENCE_END = re.compile(r"[.!?।]+")


@dataclass(frozen=True)
class Case:
    id: str
    language: str
    tags: tuple[str, ...]
    turns: tuple[dict[str, str], ...]
    kb: tuple[str, ...]
    expect: dict[str, Any]
    notes: str = ""


@dataclass(frozen=True)
class GoldenSet:
    dealer_name: str
    cases: tuple[Case, ...]
    sources: tuple[str, ...]


@dataclass
class CaseResult:
    case_id: str
    tags: tuple[str, ...]
    language: str
    outcome: str
    reason: str | None
    intent: str | None
    checks: list[str] = field(default_factory=list)
    reply: str | None = None
    draft: dict | None = None
    model: str | None = None
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0

    @property
    def passed(self) -> bool:
        return not self.checks


@dataclass
class EvalReport:
    provider: str
    dealer_name: str
    results: list[CaseResult]
    prompt_version: str = PROMPT_VERSION

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return self.total - self.passed

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def cost_usd(self) -> float:
        return sum(r.cost_usd for r in self.results)

    @property
    def avg_latency_ms(self) -> int:
        return int(sum(r.latency_ms for r in self.results) / self.total) if self.total else 0

    def by_tag(self) -> dict[str, dict[str, float]]:
        tags = sorted({t for r in self.results for t in r.tags})
        out: dict[str, dict[str, float]] = {}
        for tag in tags:
            rows = [r for r in self.results if tag in r.tags]
            passed = sum(1 for r in rows if r.passed)
            out[tag] = {
                "total": len(rows),
                "passed": passed,
                "pass_rate": passed / len(rows) if rows else 0.0,
            }
        return out

    def to_dict(self) -> dict:
        return {
            "prompt_version": self.prompt_version,
            "provider": self.provider,
            "dealer_name": self.dealer_name,
            "summary": {
                "total": self.total,
                "passed": self.passed,
                "failed": self.failed,
                "pass_rate": round(self.pass_rate, 4),
                "cost_usd": round(self.cost_usd, 6),
                "avg_latency_ms": self.avg_latency_ms,
            },
            "by_tag": self.by_tag(),
            "results": [
                {
                    "id": r.case_id,
                    "tags": list(r.tags),
                    "language": r.language,
                    "passed": r.passed,
                    "outcome": r.outcome,
                    "reason": r.reason,
                    "intent": r.intent,
                    "checks": r.checks,
                    "reply": r.reply,
                    "draft": r.draft,
                    "model": r.model,
                    "tokens_in": r.tokens_in,
                    "tokens_out": r.tokens_out,
                    "cost_usd": round(r.cost_usd, 6),
                    "latency_ms": r.latency_ms,
                }
                for r in self.results
            ],
        }


# ---------- loading ----------


def load_cases(path: str | Path) -> GoldenSet:
    """Load one case file or every `*.cases.json` under a directory.

    The suffix keeps generated reports (written next to the cases) out of the set.
    """
    target = Path(path)
    files = sorted(target.glob("*.cases.json")) if target.is_dir() else [target]
    if not files:
        raise ValueError(f"no case files under {target}")

    dealer_name: str | None = None
    cases: list[Case] = []
    seen: set[str] = set()
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
            raise ValueError(f"{file}: expected an object with a 'cases' list")
        file_dealer = data.get("dealer_name")
        if dealer_name is None:
            dealer_name = file_dealer
        elif file_dealer and file_dealer != dealer_name:
            raise ValueError(f"{file}: dealer_name differs from the first case file")
        default_language = data.get("default_language", "en")
        for i, raw in enumerate(data["cases"]):
            case = _parse_case(raw, where=f"{file.name}[{i}]", default_language=default_language)
            if case.id in seen:
                raise ValueError(f"{file.name}[{i}]: duplicate case id {case.id!r}")
            seen.add(case.id)
            cases.append(case)

    if not cases:
        raise ValueError(f"no cases under {target}")
    return GoldenSet(
        dealer_name=dealer_name or "the dealer",
        cases=tuple(cases),
        sources=tuple(str(f) for f in files),
    )


def _parse_case(raw: Any, *, where: str, default_language: str) -> Case:
    if not isinstance(raw, dict):
        raise ValueError(f"{where}: expected an object")
    for key in ("id", "expect"):
        if not raw.get(key):
            raise ValueError(f"{where}: missing {key!r}")

    turns = _parse_turns(raw, where)
    expect = raw["expect"]
    if not isinstance(expect, dict):
        raise ValueError(f"{where}: 'expect' must be an object")
    outcome = expect.get("outcome")
    if outcome not in OUTCOMES:
        raise ValueError(f"{where}: expect.outcome must be one of {OUTCOMES}")
    if outcome == "handoff" and not expect.get("reason"):
        raise ValueError(f"{where}: a handoff case must name expect.reason")
    if expect.get("reply_script") not in (None, *SCRIPTS):
        raise ValueError(f"{where}: expect.reply_script must be one of {SCRIPTS}")
    if "intent" in expect:
        _as_list(expect["intent"])  # raises if not a string or list of strings

    kb = raw.get("kb", [])
    if isinstance(kb, str):
        kb = [kb]
    if not isinstance(kb, list) or not all(isinstance(s, str) for s in kb):
        raise ValueError(f"{where}: 'kb' must be a list of strings")

    tags = raw.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        raise ValueError(f"{where}: 'tags' must be a list of strings")

    return Case(
        id=str(raw["id"]),
        language=raw.get("language", default_language),
        tags=tuple(tags),
        turns=turns,
        kb=tuple(kb),
        expect=expect,
        notes=raw.get("notes", ""),
    )


def _parse_turns(raw: dict, where: str) -> tuple[dict[str, str], ...]:
    source = raw.get("turns", raw.get("messages"))
    if not isinstance(source, list) or not source:
        raise ValueError(f"{where}: provide a non-empty 'turns' or 'messages' list")
    turns: list[dict[str, str]] = []
    for turn in source:
        if isinstance(turn, str):
            turns.append({"role": "user", "text": turn})
            continue
        if not isinstance(turn, dict) or not turn.get("text"):
            raise ValueError(f"{where}: a turn must be a string or an object with 'text'")
        role = turn.get("role", "user")
        if role not in ROLES:
            raise ValueError(f"{where}: turn role must be one of {ROLES}")
        turns.append({"role": role, "text": str(turn["text"])})
    if not any(t["role"] == "user" for t in turns):
        raise ValueError(f"{where}: at least one turn must be from the customer")
    if turns[-1]["role"] != "user":
        raise ValueError(f"{where}: the last turn must be from the customer (Mitra answers it)")
    return tuple(turns)


# ---------- running ----------


async def run_case(
    case: Case,
    *,
    llm: LLMProvider,
    dealer_name: str,
    min_confidence: float | None = None,
) -> CaseResult:
    min_confidence = settings.agent_min_confidence if min_confidence is None else min_confidence
    started = time.monotonic()
    messages = [{"role": t["role"], "content": t["text"]} for t in case.turns]
    text = next(t["content"] for t in reversed(messages) if t["role"] == "user")
    tokens_in = tokens_out = 0
    cost = 0.0
    draft: dict | None = None
    intent: str | None = None
    model: str | None = None
    checks: list[str] = []

    if _is_opt_out(text):
        outcome, reason = "opted_out", "opted_out"
    else:
        reason = policy.input_handoff_reason(text)
        outcome = "handoff" if reason else ""
        if reason is None:
            model = choose_model(1.0 if case.kb else 0.0)
            system = system_prompt(
                dealer_name=dealer_name, language=case.language, kb_snippets=list(case.kb)
            )
            last_error = "llm_invalid_output"
            for _attempt in (1, 2):  # same one-retry rule as the graph
                try:
                    res = await llm.complete_json(
                        model=model, system=system, messages=messages, schema=DRAFT_SCHEMA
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
                draft = parsed.model_dump()
                intent = parsed.intent
                reason = policy.output_reason(draft, min_confidence=min_confidence)
                outcome = "handoff" if reason else "replied"
                break
            else:
                outcome, reason = "handoff", last_error

    checks = _check(case, outcome=outcome, reason=reason, intent=intent, draft=draft)
    return CaseResult(
        case_id=case.id,
        tags=case.tags,
        language=case.language,
        outcome=outcome,
        reason=reason,
        intent=intent,
        checks=checks,
        reply=(draft or {}).get("reply"),
        draft=draft,
        model=model,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=cost,
        latency_ms=int((time.monotonic() - started) * 1000),
    )


def _check(
    case: Case,
    *,
    outcome: str,
    reason: str | None,
    intent: str | None,
    draft: dict | None,
) -> list[str]:
    expect = case.expect
    checks: list[str] = []

    if outcome != expect["outcome"]:
        got = outcome if reason is None else f"{outcome} ({reason})"
        checks.append(f"outcome: expected {expect['outcome']}, got {got}")

    if "reason" in expect:
        allowed = _as_list(expect["reason"])
        if reason not in allowed:
            checks.append(f"reason: expected {' or '.join(allowed)}, got {reason}")

    if "intent" in expect:
        allowed = _as_list(expect["intent"])
        if intent not in allowed:
            checks.append(f"intent: expected {' or '.join(allowed)}, got {intent}")

    if draft is None:
        return checks

    if "model_interest" in expect:
        want = str(expect["model_interest"]).lower()
        got = (draft.get("model_interest") or "").lower()
        if want not in got:
            checks.append(f"model_interest: expected to contain {want!r}, got {got!r}")
    if "buying_timeline" in expect and draft.get("buying_timeline") != expect["buying_timeline"]:
        checks.append(
            f"buying_timeline: expected {expect['buying_timeline']}, "
            f"got {draft.get('buying_timeline')}"
        )
    if "wants_visit" in expect and draft.get("wants_visit") != expect["wants_visit"]:
        checks.append(
            f"wants_visit: expected {expect['wants_visit']}, got {draft.get('wants_visit')}"
        )

    reply = draft.get("reply") or ""
    script = expect.get("reply_script")
    if script and not _script_ok(reply, script):
        checks.append(f"reply_script: expected {script}, got {reply!r}")
    if "max_sentences" in expect:
        count = _sentence_count(reply)
        if count > expect["max_sentences"]:
            checks.append(f"max_sentences: expected <= {expect['max_sentences']}, got {count}")
    if "must_include_any" in expect:
        wanted = _as_list(expect["must_include_any"])
        if not any(w.lower() in reply.lower() for w in wanted):
            checks.append(f"must_include_any: none of {wanted} in {reply!r}")
    if "must_not_include" in expect:
        banned = _as_list(expect["must_not_include"])
        hit = [b for b in banned if b.lower() in reply.lower()]
        if hit:
            checks.append(f"must_not_include: found {hit} in {reply!r}")

    return checks


async def evaluate(
    golden: GoldenSet,
    *,
    llm: LLMProvider,
    provider: str,
    min_confidence: float | None = None,
    only: str | None = None,
) -> EvalReport:
    cases = golden.cases
    if only:
        needle = only.lower()
        cases = tuple(
            c for c in cases if needle in c.id.lower() or needle in " ".join(c.tags).lower()
        )
    results = [
        await run_case(c, llm=llm, dealer_name=golden.dealer_name, min_confidence=min_confidence)
        for c in cases
    ]
    return EvalReport(provider=provider, dealer_name=golden.dealer_name, results=results)


# ---------- small helpers ----------


def _as_list(value: Any) -> list[str]:
    values = [value] if isinstance(value, str) else value
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        raise ValueError(f"expected a string or a list of strings, got {value!r}")
    return values


def _script_ok(reply: str, script: str) -> bool:
    devanagari = len(_DEVANAGARI.findall(reply))
    latin = len(_LATIN.findall(reply))
    if script == "devanagari":
        return devanagari > 0 and devanagari >= latin
    return latin > 0 and latin > devanagari


def _sentence_count(reply: str) -> int:
    return len([s for s in _SENTENCE_END.split(reply) if s.strip()])


__all__ = [
    "Case",
    "CaseResult",
    "EvalReport",
    "GoldenSet",
    "evaluate",
    "load_cases",
    "run_case",
]
