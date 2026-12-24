# AGT-07: Claude authentication and local tracing

- **Date:** 2026-12-24
- **Who:** Codex
- **Branch / PR:** agt-07-claude-tracing
- **Status:** partly done

## What was done

- Corrected the primary Anthropic credential mapping and updated the local root environment to Haiku 5.5 and Sonnet 5.5.
- Added an opt-in test that checks the persisted run using the configured provider.

## Files changed (main ones)

- `packages/llm/factory.py`
- `apps/api/tests/test_tracing.py`, `test_llm_fallback.py`, `test_llm_openai_compatible.py`

## Decisions made

- Restored the documented provider configuration. The live test accepts replies and low-confidence handoffs.

## Tests run and results

```
Tracing and provider suites: 41 passed, 1 opt-in test skipped.
AGT07_LIVE=1 test_live_claude_agent_run: 1 passed in 3.23s.
claude-sonnet-5-5 riva-v2 replied 489 189
Ruff: All checks passed!
mypy: Success: no issues found in 4 source files.
```

## Left to do / follow-ups

- Verify Langfuse delivery in staging and production.
- Reconcile duplicate migration 0032 revisions before integrating the agent branch with main.

## Notes for the next person or agent

- Run from the repository root with the dedicated test database, fake WhatsApp, disabled tracing and `AGT07_LIVE=1`. The live test incurs API usage.
