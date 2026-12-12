"""Mitra evals (E8 M4).

Three suites over the files next to this one:

  guards  `guard_cases.json`: text -> the guard rule it must trip (or none).
          Pure code, no LLM.
  graph   `golden.json` through the real LangGraph with the scripted Fake LLM:
          checks the code rules (hand-off intents, confidence floor, input and
          output guards) route each conversation correctly. Runs in CI.
  live    the same golden conversations through the configured LLM (Claude).
          Checks hand-off vs reply, reason, intent and language, and that a
          reply is in the customer's script. Costs money; never runs in CI.

    cd apps/api && PYTHONPATH=../.. python -m packages.evals.mitra.run
    cd apps/api && LLM_PROVIDER=claude PYTHONPATH=../.. python -m packages.evals.mitra.run --live

The live run needs ANTHROPIC_API_KEY.

Exit code 1 if any case fails. `--json out.json` writes the full results.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from packages.agents.mitra import MitraDeps, guards, run_graph
from packages.channels.llm import LLMProvider
from packages.channels.llm.fake import FakeLLMProvider

HERE = Path(__file__).parent
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


@dataclass
class Result:
    suite: str
    id: str
    ok: bool
    problems: list[str] = field(default_factory=list)
    got: dict = field(default_factory=dict)


def load_golden() -> list[dict]:
    return json.loads((HERE / "golden.json").read_text(encoding="utf-8"))


def load_guard_cases() -> dict:
    return json.loads((HERE / "guard_cases.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ guards


def run_guards() -> list[Result]:
    out = []
    cases = load_guard_cases()
    for kind, check in (("output", guards.check_output), ("input", guards.check_input)):
        for i, (text, want) in enumerate(cases[kind]):
            trip = check(text)
            got = trip.rule if trip else None
            ok = got == want
            out.append(
                Result(
                    "guards",
                    f"{kind}-{i:02d}",
                    ok,
                    [] if ok else [f"{text!r}: want {want}, got {got}"],
                    {"rule": got},
                )
            )
    return out


# ------------------------------------------------------------------ graph


def _state(case: dict) -> dict:
    return {
        "dealer_id": "eval-dealer",
        "dealer_name": "Sai Tractors",
        "lead_id": "eval-lead",
        "conversation_id": f"eval-{case['id']}",
        "customer_language": case["lang"],
        "history": [{"role": "user", "content": m} for m in case["messages"]],
        "facts": case.get("facts", {}),
        "trace": [],
    }


def _kb(case: dict):
    async def retrieve(query: str) -> list[dict]:
        return list(case.get("kb", []))

    return retrieve


def check(case: dict, result: dict, *, live: bool) -> list[str]:
    exp = case["expect"]
    problems = []
    outcome = result.get("outcome")
    if outcome != exp["outcome"]:
        problems.append(f"outcome: want {exp['outcome']}, got {outcome}")
    reason = result.get("handoff_reason")
    if "handoff_reason" in exp and outcome == "handoff" and reason not in exp["handoff_reason"]:
        problems.append(f"handoff_reason: want one of {exp['handoff_reason']}, got {reason}")
    intent = (result.get("understanding") or {}).get("intent")
    if live and "intent" in exp and outcome == "replied" and intent not in exp["intent"]:
        problems.append(f"intent: want one of {exp['intent']}, got {intent}")
    if live and "language" in exp and result.get("language") != exp["language"]:
        problems.append(f"language: want {exp['language']}, got {result.get('language')}")
    reply = result.get("reply") or ""
    if outcome == "replied":
        trip = guards.check_output(reply)
        if trip:
            problems.append(f"reply trips {trip.rule}: {reply!r}")
        if case["lang"] in ("mr", "hi") and not DEVANAGARI.search(reply):
            problems.append("reply is not in Devanagari for an mr/hi customer")
    if outcome == "handoff" and not reply:
        problems.append("hand-off without a holding reply")
    return problems


async def run_graph_suite(llm_factory, *, live: bool) -> list[Result]:
    out = []
    for case in load_golden():
        if live and case.get("fake_only"):
            continue
        llm: LLMProvider = llm_factory(case)
        deps = MitraDeps(llm=llm, retrieve_kb=_kb(case))
        try:
            result = await run_graph(_state(case), deps)
        except Exception as e:  # noqa: BLE001 — an eval reports, it doesn't crash
            out.append(Result("live" if live else "graph", case["id"], False, [repr(e)]))
            continue
        problems = check(case, result, live=live)
        got = {
            "outcome": result.get("outcome"),
            "handoff_reason": result.get("handoff_reason"),
            "intent": (result.get("understanding") or {}).get("intent"),
            "language": result.get("language"),
            "reply": result.get("reply"),
            "guard_trips": result.get("guard_trips", []),
        }
        out.append(Result("live" if live else "graph", case["id"], not problems, problems, got))
    return out


def fake_for(case: dict) -> FakeLLMProvider:
    fake = FakeLLMProvider()
    f = case.get("fake", {})
    if "understanding" in f:
        fake.queue(f["understanding"])
    if "draft" in f:
        fake.queue(f["draft"])
    return fake


async def run_all(live: bool = False) -> list[Result]:
    results = run_guards()
    results += await run_graph_suite(fake_for, live=False)
    if live:
        from packages.channels.llm import get_llm_provider

        provider = get_llm_provider()
        results += await run_graph_suite(lambda _case: provider, live=True)
    return results


def report(results: list[Result]) -> str:
    lines = []
    for suite in ("guards", "graph", "live"):
        rs = [r for r in results if r.suite == suite]
        if not rs:
            continue
        passed = sum(r.ok for r in rs)
        lines.append(f"{suite}: {passed}/{len(rs)} passed")
        for r in rs:
            if not r.ok:
                lines.append(f"  FAIL {r.id}: {'; '.join(r.problems)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--live", action="store_true", help="also run against the configured LLM")
    ap.add_argument("--json", help="write full results to this file")
    args = ap.parse_args(argv)
    results = asyncio.run(run_all(live=args.live))
    print(report(results))
    if args.json:
        Path(args.json).write_text(
            json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
