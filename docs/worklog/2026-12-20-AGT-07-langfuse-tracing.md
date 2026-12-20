# AGT-07: Langfuse tracing with prompt version

- **Date:** 2026-12-20
- **Who:** OpenCode
- **Branch / PR:** sprint/agt-support-recovery / pending
- **Status:** partly done (code + tests complete; staging/prod deployment verification pending credentials)

## What was done

- Added `packages/observability`: `Tracer` protocol, `NoOpTracer` (default when unconfigured),
  and `LangfuseTracer` posting a `trace-create` batch to `{LANGFUSE_HOST}/api/public/ingestion`
  with Basic auth (`public:secret`).
- Trace body carries `prompt_version`, `model`, `outcome`, `reason`, `intent`, tokens,
  cost, latency and step trace in metadata; `userId=dealer:<id>`; `sessionId` is a SHA-256
  pseudonym of the customer id; environment from `ENV`. No phone numbers, names, message
  text or replies are sent.
- Wired `agent_service._run` to emit a trace for every recorded run (replied, handoff,
  disabled, superseded, budget exceeded), including the prompt version from `PROMPT_VERSION`.
- Tracing failures are logged and swallowed; they never fail an agent run.
- Added settings `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`,
  `TRACING_ENABLED` and documented them in `.env.example`.

## Files changed (main ones)

- `packages/observability/__init__.py`, `packages/observability/tracer.py` (new)
- `apps/api/app/services/agent_service.py`, `apps/api/app/core/config.py`
- `apps/api/tests/test_tracing.py` (new)

## Decisions made

- Vendor-neutral `Tracer` interface with a no-op default; Langfuse is configuration-driven
  so local/test runs stay offline.
- Trace only metadata; message bodies are never sent to the observability vendor.

## Tests run and results

```
pytest -q tests/test_tracing.py tests/test_agent.py   (LLM_PROVIDER=fake)
29 passed in 13.41s

ruff check apps/api -> All checks passed!
ruff check packages/observability -> All checks passed!
```

## Left to do / follow-ups

- Set `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` in staging and
  production secrets, deploy, and verify a trace with `prompt_version` appears in Langfuse.
- This machine has no AWS/staging access or Langfuse credentials, so the live check is
  recorded as pending in PROGRESS blockers.

## Notes for the next person or agent

- `LangfuseTracer.build_batch` is pure; if the Langfuse ingestion schema changes, update it
  and `tests/test_tracing.py::test_langfuse_tracer_posts_ingestion_batch_with_prompt_version`.
