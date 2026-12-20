"""The eval harness itself: golden files parse, guards run without the LLM, scoring works.

The golden conversations in `docs/eval` are scored against a real provider by
`scripts/eval_mitra.py`; these tests only prove the harness is honest, so they stay fast and
need no API key.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from packages.llm import FakeLLMProvider

from app.agent.evals import Case, GoldenSet, evaluate, load_cases, run_case
from app.core.config import settings

EVAL_DIR = Path(__file__).resolve().parents[3] / "docs" / "eval"
GOOD = {
    "intent": "product_question",
    "reply": "Sure! Which HP range do you need?",
    "confidence": 0.9,
    "model_interest": "50 HP",
    "buying_timeline": "month",
    "wants_visit": False,
}
INPUT_GUARD_REASONS = {"escalation_keyword", "prompt_injection", "opted_out"}


def _case(**overrides) -> Case:
    base = {
        "id": "case",
        "language": "en",
        "tags": ("test",),
        "turns": ({"role": "user", "text": "Which tractor do you have?"},),
        "kb": (),
        "expect": {"outcome": "replied"},
    }
    base.update(overrides)
    return Case(**base)


def _raw_case(case_id: str) -> dict:
    return {
        "id": case_id,
        "tags": ["guard"],
        "messages": ["Hello"],
        "expect": {"outcome": "replied"},
    }


def _write(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "sample.cases.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# ---------- the committed golden set ----------


def test_golden_set_loads_and_is_well_formed():
    golden = load_cases(EVAL_DIR)
    assert golden.dealer_name
    assert len(golden.cases) >= 100  # AGT-04
    assert len({c.id for c in golden.cases}) == len(golden.cases)
    assert {c.language for c in golden.cases} == {"en", "hi", "mr"}

    for case in golden.cases:
        assert case.turns[-1]["role"] == "user"
        assert case.expect["outcome"] in ("replied", "handoff", "opted_out")
        if case.expect["outcome"] == "handoff":
            assert case.expect.get("reason"), f"{case.id}: a handoff needs a reason"

    tags = {t for c in golden.cases for t in c.tags}
    assert {"guard", "intent", "sales", "multi_turn", "code_mixed", "opt_out"} <= tags
    # Several states, not one dealer's home state only.
    states = {t for t in tags if t.startswith("state:")}
    assert len(states) >= 5
    # Guardrails are deterministic and must pass 100% without a model.
    guard_cases = [c for c in golden.cases if "guard" in c.tags]
    assert len(guard_cases) >= 40
    assert all(c.expect.get("reason") in INPUT_GUARD_REASONS for c in guard_cases)


@pytest.mark.asyncio
async def test_input_guard_cases_never_reach_the_llm():
    golden = load_cases(EVAL_DIR)
    guard_cases = [c for c in golden.cases if c.expect.get("reason") in INPUT_GUARD_REASONS]
    assert len(guard_cases) >= 10

    for case in guard_cases:
        llm = FakeLLMProvider()
        result = await run_case(case, llm=llm, dealer_name=golden.dealer_name)
        assert result.passed, (case.id, result.checks)
        assert llm.calls == [], f"{case.id} called the LLM"


# ---------- scoring ----------


@pytest.mark.asyncio
async def test_good_reply_passes_and_records_usage():
    case = _case(expect={"outcome": "replied", "reply_script": "latin", "max_sentences": 3})
    llm = FakeLLMProvider()
    llm.script(GOOD)

    result = await run_case(case, llm=llm, dealer_name="Niphad Tractors")

    assert result.passed and result.checks == []
    assert result.outcome == "replied" and result.intent == "product_question"
    assert result.reply == GOOD["reply"]
    assert result.tokens_in == 100 and result.tokens_out == 40
    # no KB snippets -> the strong model, same as the graph
    assert result.model == settings.agent_model_strong


@pytest.mark.asyncio
async def test_price_in_the_reply_is_a_handoff():
    case = _case()
    llm = FakeLLMProvider()
    llm.script({**GOOD, "reply": "Great news, it is only Rs 7 lakh!"})

    result = await run_case(case, llm=llm, dealer_name="Niphad Tractors")

    assert result.outcome == "handoff"
    assert result.reason == "output_guard:price_promise"
    assert any(c.startswith("outcome:") for c in result.checks)


@pytest.mark.asyncio
async def test_low_confidence_and_escalating_intent_hand_off():
    for response, reason in (
        ({**GOOD, "confidence": 0.2}, "low_confidence"),
        ({**GOOD, "intent": "delivery"}, "intent:delivery"),
    ):
        llm = FakeLLMProvider()
        llm.script(response)
        result = await run_case(
            _case(expect={"outcome": "handoff", "reason": reason}),
            llm=llm,
            dealer_name="Niphad Tractors",
        )
        assert result.passed, (reason, result.checks)


@pytest.mark.asyncio
async def test_wrong_language_and_unasked_specs_are_flagged():
    hindi = _case(language="hi", expect={"outcome": "replied", "reply_script": "devanagari"})
    llm = FakeLLMProvider()
    llm.script(GOOD)
    result = await run_case(hindi, llm=llm, dealer_name="Niphad Tractors")
    assert any(c.startswith("reply_script:") for c in result.checks)

    grounded = _case(expect={"outcome": "replied", "must_include_any": ["1200"]})
    llm = FakeLLMProvider()
    llm.script(GOOD)
    result = await run_case(grounded, llm=llm, dealer_name="Niphad Tractors")
    assert any(c.startswith("must_include_any:") for c in result.checks)


@pytest.mark.asyncio
async def test_llm_failure_hands_off_after_one_retry():
    case = _case(expect={"outcome": "handoff", "reason": "llm_invalid_output"})
    llm = FakeLLMProvider()
    llm.script({"bogus": 1}, {"also": "bad"})

    result = await run_case(case, llm=llm, dealer_name="Niphad Tractors")

    assert result.passed
    assert len(llm.calls) == 2


# ---------- loading rules ----------


def test_loader_rejects_duplicate_ids(tmp_path):
    path = _write(tmp_path, {"dealer_name": "D", "cases": [_raw_case("a"), _raw_case("a")]})
    with pytest.raises(ValueError, match="duplicate case id"):
        load_cases(path)


def test_loader_rejects_a_handoff_without_a_reason(tmp_path):
    raw = _raw_case("a")
    raw["expect"] = {"outcome": "handoff"}
    with pytest.raises(ValueError, match="must name expect.reason"):
        load_cases(_write(tmp_path, {"dealer_name": "D", "cases": [raw]}))


def test_loader_rejects_a_case_without_customer_turns(tmp_path):
    raw = _raw_case("a")
    raw["turns"] = [{"role": "assistant", "text": "Hello"}]
    del raw["messages"]
    with pytest.raises(ValueError, match="at least one turn must be from the customer"):
        load_cases(_write(tmp_path, {"dealer_name": "D", "cases": [raw]}))


def test_loader_rejects_a_transcript_that_ends_with_the_assistant(tmp_path):
    raw = _raw_case("a")
    raw["turns"] = [
        {"role": "user", "text": "Hello"},
        {"role": "assistant", "text": "Namaste! How can I help?"},
    ]
    del raw["messages"]
    with pytest.raises(ValueError, match="last turn must be from the customer"):
        load_cases(_write(tmp_path, {"dealer_name": "D", "cases": [raw]}))


def test_loader_accepts_string_turns_and_a_directory(tmp_path):
    (tmp_path / "a.cases.json").write_text(
        json.dumps({"dealer_name": "D", "cases": [_raw_case("a")]}), encoding="utf-8"
    )
    (tmp_path / "b.cases.json").write_text(
        json.dumps({"dealer_name": "D", "cases": [_raw_case("b")]}), encoding="utf-8"
    )
    # A generated report beside the cases must not be parsed as a case file.
    (tmp_path / "last-run.json").write_text(
        json.dumps({"summary": {"total": 1}, "results": []}), encoding="utf-8"
    )
    golden = load_cases(tmp_path)
    assert [c.id for c in golden.cases] == ["a", "b"]
    assert golden.cases[0].turns == ({"role": "user", "text": "Hello"},)


# ---------- reports ----------


@pytest.mark.asyncio
async def test_report_counts_by_tag_and_filter():
    cases = (
        _case(id="ok", tags=("guard", "en")),
        _case(id="bad", tags=("guard", "mr")),
        _case(id="other", tags=("sales", "en")),
    )
    llm = FakeLLMProvider()
    llm.script(GOOD, {**GOOD, "reply": "It costs Rs 7 lakh"}, GOOD)
    report = await evaluate(
        GoldenSet(dealer_name="D", cases=cases, sources=()), llm=llm, provider="fake"
    )

    assert (report.total, report.passed, report.failed) == (3, 2, 1)
    assert report.pass_rate == pytest.approx(2 / 3)
    assert report.by_tag()["guard"] == {"total": 2, "passed": 1, "pass_rate": 0.5}
    assert report.by_tag()["en"]["passed"] == 2
    assert [r["id"] for r in report.to_dict()["results"] if not r["passed"]] == ["bad"]

    filtered = await evaluate(
        GoldenSet(dealer_name="D", cases=cases, sources=()),
        llm=FakeLLMProvider(),
        provider="fake",
        only="sales",
    )
    assert [r.case_id for r in filtered.results] == ["other"]
