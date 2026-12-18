"""Run Mitra's golden-conversation eval set. From the repo root:

    python -m scripts.eval_mitra --cases docs/eval
    python -m scripts.eval_mitra --fake     # harness smoke test, no API key, no signal

Uses whatever LLM the API is configured with (`LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`,
`AGENT_MODEL_CHEAP` / `AGENT_MODEL_STRONG`). Exits 1 when the pass rate is below the threshold.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "apps" / "api"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.agent.evals import EvalReport, evaluate, load_cases
from app.agent.prompts import PROMPT_VERSION
from app.core.config import settings

from packages.llm import FakeLLMProvider, get_llm_provider

DEFAULT_CASES = "docs/eval"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Score Mitra against the golden conversations."
    )
    parser.add_argument("--cases", default=DEFAULT_CASES, help="case file or directory")
    parser.add_argument(
        "--fake", action="store_true", help="use the deterministic provider"
    )
    parser.add_argument(
        "--filter", default=None, help="only cases whose id or tag contains this"
    )
    parser.add_argument("--min-pass-rate", type=float, default=0.9)
    parser.add_argument(
        "--json", dest="json_path", default=None, help="write a full report here"
    )
    parser.add_argument("--verbose", action="store_true", help="print every reply")
    return parser.parse_args(argv)


def _resolve_cases(path: str) -> Path:
    target = Path(path)
    if target.exists():
        return target
    fallback = ROOT / path
    if fallback.exists():
        return fallback
    raise SystemExit(f"case path not found: {path}")


def _print(report: EvalReport, *, verbose: bool) -> None:
    for r in report.results:
        status = "PASS" if r.passed else "FAIL"
        decision = r.outcome + (f"/{r.reason}" if r.reason else "")
        timing = f"{r.latency_ms} ms"
        print(f"{status}  {r.case_id:<32} {decision:<40} {timing:>8}")
        for check in r.checks:
            print(f"      - {check}")
        if verbose and r.reply:
            print(f"      reply: {r.reply}")

    print()
    if report.by_tag():
        tags = ", ".join(
            f"{tag} {int(v['passed'])}/{int(v['total'])}"
            for tag, v in report.by_tag().items()
        )
        print(f"by tag: {tags}")
    print(
        f"{report.passed}/{report.total} passed ({report.pass_rate:.0%})"
        f" · ${report.cost_usd:.4f} · avg {report.avg_latency_ms} ms"
    )


async def _main(args: argparse.Namespace) -> int:
    golden = load_cases(_resolve_cases(args.cases))
    if args.fake:
        llm, provider = FakeLLMProvider(), "fake"
    else:
        try:
            llm = get_llm_provider()
        except RuntimeError as e:
            print(f"LLM is not configured: {e}", file=sys.stderr)
            return 2
        provider = settings.llm_provider
        if provider == "fake":
            print(
                "LLM_PROVIDER is 'fake': replies come from a keyword heuristic, so this run "
                "measures nothing. Configure a real provider or pass --fake.",
                file=sys.stderr,
            )
            return 2

    report = await evaluate(golden, llm=llm, provider=provider, only=args.filter)
    if report.total == 0:
        print("no cases matched the filter", file=sys.stderr)
        return 2

    print(
        f"Mitra eval · prompt {PROMPT_VERSION} · {provider} · models "
        f"{settings.agent_model_cheap} / {settings.agent_model_strong} · {report.total} cases\n"
    )
    _print(report, verbose=args.verbose)
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"report written to {args.json_path}")
    return 0 if report.pass_rate >= args.min_pass_rate else 1


def main(argv: list[str] | None = None) -> int:
    # Golden replies include Devanagari; a Windows console defaults to cp1252 and would crash.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    return asyncio.run(_main(_parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
