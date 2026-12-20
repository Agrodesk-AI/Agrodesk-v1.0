"""Benchmark candidate LLM models on the golden eval set (AGT-01).

Runs every case in `docs/eval` against each candidate model (as both cheap and strong,
so model routing cannot hide a weak model) and prints pass rate per language, cost and
latency. From the repo root:

    python -m scripts.bench_llm --provider anthropic \
        --models claude-haiku-5-5,claude-sonnet-5-5

Needs the provider's API key in the environment (or `.env`):
  - anthropic: ANTHROPIC_API_KEY or LLM_API_KEY
  - openai_compatible: LLM_BASE_URL + LLM_API_KEY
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

from app.agent.evals import evaluate, load_cases
from app.agent.prompts import PROMPT_VERSION
from app.core.config import settings

from packages.llm import AnthropicLLMProvider, LLMProvider, OpenAICompatibleProvider

DEFAULT_CASES = "docs/eval"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark LLM models on the Mitra eval set.")
    parser.add_argument("--cases", default=DEFAULT_CASES)
    parser.add_argument(
        "--provider", default="anthropic", choices=["anthropic", "openai_compatible"]
    )
    parser.add_argument("--models", required=True, help="comma-separated model ids")
    parser.add_argument("--filter", default=None)
    parser.add_argument("--min-pass-rate", type=float, default=0.0)
    parser.add_argument("--json", dest="json_path", default=None)
    return parser.parse_args(argv)


def _provider(name: str) -> LLMProvider:
    if name == "anthropic":
        key = settings.anthropic_api_key or settings.llm_api_key
        if not key:
            raise SystemExit("ANTHROPIC_API_KEY or LLM_API_KEY is required")
        return AnthropicLLMProvider(
            api_key=key,
            timeout=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            pricing=settings.llm_pricing,
        )
    if not settings.llm_base_url or not settings.llm_api_key:
        raise SystemExit("LLM_BASE_URL and LLM_API_KEY are required for openai_compatible")
    return OpenAICompatibleProvider(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        json_mode=settings.llm_json_mode,
        temperature=settings.llm_temperature,
        max_output_tokens=settings.llm_max_output_tokens,
        pricing=settings.llm_pricing,
    )


async def _main(args: argparse.Namespace) -> int:
    golden = load_cases(args.cases if Path(args.cases).exists() else ROOT / args.cases)
    llm = _provider(args.provider)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    summary: dict[str, dict] = {}
    for model in models:
        # Pin both tiers to the candidate so every case is answered by this model.
        settings.agent_model_cheap = model
        settings.agent_model_strong = model
        report = await evaluate(
            golden, llm=llm, provider=f"{args.provider}:{model}", only=args.filter
        )
        by_lang: dict[str, dict[str, float]] = {}
        for lang in sorted({r.language for r in report.results}):
            rows = [r for r in report.results if r.language == lang]
            passed = sum(1 for r in rows if r.passed)
            by_lang[lang] = {
                "total": len(rows),
                "passed": passed,
                "pass_rate": round(passed / len(rows), 4),
            }
        guard_rows = [r for r in report.results if "guard" in r.tags]
        guard_passed = sum(1 for r in guard_rows if r.passed)
        data = {
            "model": model,
            "total": report.total,
            "passed": report.passed,
            "pass_rate": round(report.pass_rate, 4),
            "guard_pass_rate": round(guard_passed / len(guard_rows), 4) if guard_rows else 1.0,
            "cost_usd": round(report.cost_usd, 6),
            "avg_latency_ms": report.avg_latency_ms,
            "by_language": by_lang,
            "failed": [
                {"id": r.case_id, "checks": r.checks} for r in report.results if not r.passed
            ],
        }
        summary[model] = data
        print(
            f"{model}: {report.passed}/{report.total} ({report.pass_rate:.0%}) "
            f"guard {data['guard_pass_rate']:.0%} · ${report.cost_usd:.4f} · "
            f"avg {report.avg_latency_ms} ms"
        )
        for lang, row in by_lang.items():
            print(f"  {lang}: {int(row['passed'])}/{int(row['total'])} ({row['pass_rate']:.0%})")
        for item in data["failed"]:
            print(f"  FAIL {item['id']}: {item['checks']}")

    print(f"\nprompt {PROMPT_VERSION}")
    if args.json_path:
        Path(args.json_path).write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"report written to {args.json_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    return asyncio.run(_main(_parse_args(argv)))


if __name__ == "__main__":
    raise SystemExit(main())
