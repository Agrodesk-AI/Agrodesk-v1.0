# AGT-02: Real LLM provider with timeouts, retries and fallback

- **Date:** 2026-12-20
- **Who:** OpenCode
- **Branch / PR:** sprint/agt-support-recovery / pending
- **Status:** done

## What was done

- Added `FallbackLLMProvider` (`packages/llm/fallback.py`): wraps a primary and a fallback
  provider. The fallback is called only after the primary exhausted its own retries on a
  transient failure (timeout, network error, 429/5xx, `llm_retries_exhausted`). Configuration
  and prompt errors (400/401/403/404, invalid JSON) are re-raised immediately.
- Model ids are mapped per tier (`AGENT_MODEL_CHEAP`/`STRONG` -> `LLM_FALLBACK_MODEL_CHEAP`/`STRONG`)
  so the fallback vendor's model and pricing are used; `LLMResult.provider` records which
  adapter answered (`primary->fallback` when the fallback served the call).
- Rebuilt `AnthropicLLMProvider` on the same contract as `OpenAICompatibleProvider`: per-call
  httpx client with timeout, bounded exponential-backoff retries on 408/409/425/429/5xx/529,
  stable `LLMError` codes (`llm_timeout`, `llm_http:<status>`, `llm_retries_exhausted:<last>`),
  pricing from `LLM_PRICING` with a family fallback, and fenced-JSON parsing shared via
  `parse_json_object`.
- Factory: `LLM_FALLBACK_ENABLED` builds `FallbackLLMProvider` around the primary;
  `LLM_PROVIDER=anthropic` accepts `ANTHROPIC_API_KEY` or `LLM_API_KEY`.
- Documented the new settings in `.env.example`.

## Files changed (main ones)

- `packages/llm/base.py`, `packages/llm/anthropic.py`, `packages/llm/openai_compatible.py`,
  `packages/llm/fallback.py` (new), `packages/llm/factory.py`, `packages/llm/__init__.py`
- `apps/api/app/core/config.py`, `.env.example`
- `apps/api/tests/test_llm_fallback.py` (new)

## Decisions made

- Fallback only on transient errors, never on configuration errors (recorded in DECISIONS).
- Fallback is opt-in (`LLM_FALLBACK_ENABLED=false` by default) so local/test runs stay fake.

## Tests run and results

```
pytest -q tests/test_llm_fallback.py tests/test_llm_openai_compatible.py
35 passed in 0.08s

ruff check apps/api -> All checks passed!
ruff format --check (changed files) -> clean
```

## Left to do / follow-ups

- AGT-01 picks the production primary/fallback models with a live hi/mr benchmark.
- AGT-07 attaches Langfuse traces to agent runs.

## Notes for the next person or agent

- `.env` on this machine still points `LLM_PROVIDER=openai_compatible` at
  `https://api.anthropic.com/v1`, which is not an OpenAI-compatible endpoint. Use
  `LLM_PROVIDER=anthropic` with the Anthropic key for live runs.
