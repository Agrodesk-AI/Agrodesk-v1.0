# VOICE-01: one voice stack — review the Pipecat prototype

- **Date:** 2026-12-19
- **Who:** OpenCode
- **Branch / PR:** `voice-01-adr` / #16 (merged 2026-12-20)
- **Status:** decision recorded and merged; pending founder sign-off on retiring the external agent

## What was done

- Reviewed the unmerged voice branch `claude/pipecat-installation-review-40ee9a` (same lineage as `claude/agitated-sinoussi-febc08`).
- Recorded a proposed decision in `docs/DECISIONS.md`: keep one voice stack (Pipecat + Sarvam, telephony behind the voice interface), use the prototype as the starting point for VOICE-04, and retire the separate agrodesk.xyz agent as a production path.
- Updated the VOICE section of `docs/ROADMAP.md` so the “Built” line reflects the prototype and VOICE-03/04 carry the porting constraints.
- No application code or migrations changed.

## What the branch contains

Four commits from 2026-12-15, about 2,029 added lines:

- `apps/api/app/voice/base_pipeline.py` — Pipecat pipeline, Sarvam STT/TTS, Silero VAD, tool-call adapter, transcript collector, call logging.
- `apps/api/app/voice/agents/` — Mitra, Kisan Mitra, customer support, money recovery.
- `apps/api/app/routers/voice.py` — Plivo answer URL and bidirectional WebSocket.
- `apps/api/app/models/voice_call_log.py` + `0020_voice_call_logs.py` — RLS-enabled call log.
- `pipecat-ai[sarvam,silero,websocket]>=1.18` and `plivo>=4.60` dependencies.
- No tests.

## Review findings

- **Blocking:** the WebSocket trusts `dealer_id`, caller phone, customer and farmer ids from query parameters; neither endpoint verifies a Plivo signature. RLS context is built from caller-supplied data.
- **Blocking:** price/discount/delivery/subsidy rules are prompt-only; the text agents have tested code guards, but voice output goes straight to TTS.
- **Blocking:** `call_disclaimer_text` is never spoken; no recording consent, DND/TRAI check, retention rule or transcript redaction (VOICE-02, VOICE-05).
- **Blocking:** no tests for tenant isolation, kill switch, tools or consent.
- **Architecture:** vendor code is app-local instead of `packages/channels/voice`; no interface or fake.
- **Cost:** bypasses `packages/llm`, the AGT-08 token ledger and usage limits; call-log token/cost columns are never populated.
- **Stale scope:** predates REPO-01 and the Mitra→Riva rename; customer support and money recovery are not in the v1 roadmap.
- **Migration:** `0020` collides with `0020_link_revoke`; porting must renumber it to `0032`.
- **Broken call setup:** the answer URL emits `wss://{host}/voice/plivo/ws` with the placeholder never substituted and forwards only `agent_type`, `language`, `dealer_name`; `dealer_id`, `caller_phone`, `customer_id` and `farmer_id` reach the WebSocket empty.
- **Operations:** Pipecat/Plivo dependencies need pinning and Python 3.12 verification. The kill switch returns spoken XML plus `<Hangup/>` from the answer URL (not HTTP 503), and the WebSocket path has no kill-switch check.

## Files changed (main ones)

- `docs/DECISIONS.md`
- `docs/ROADMAP.md`
- `docs/worklog/2026-12-19-VOICE-01-voice-adr.md`
- `CHANGELOG.md`

## Decisions made

- One voice stack, not two. The in-repo Pipecat prototype is the starting point; the separate agrodesk.xyz agent is proposed for retirement.
- VOICE-04 is a port, not a merge: rebase, renumber the migration, move Sarvam behind `packages/channels/voice`, verify Plivo requests, resolve the dealer from the called number, add code-level guardrails and tests.
- Plivo remains a candidate for VOICE-03; the formal vendor decision is still open.

## Tests run and results

```
git diff --check                         -> clean
git log/branch inspection                -> 4 unmerged commits, 20 files, no tests
ruff/mypy on the branch                  -> not run: dependencies (pipecat-ai, plivo) are not installed and the branch is not merged
```

No application behaviour changed, so no runtime tests were added.

## Left to do / follow-ups

- Founder sign-off on retiring the agrodesk.xyz agent (VOICE-01).
- VOICE-02 legal review (TRAI/DND, recording consent) before any pilot.
- VOICE-03 formal telephony vendor decision; verify Plivo commercial terms and DLT requirements.
- VOICE-04 port the prototype with the fixes listed above; add tests and renumber the migration to `0032`.
- VOICE-05 AI disclosure, recording consent, human takeover, transcript on the lead.

## Notes for the next person or agent

- Do not merge `claude/pipecat-installation-review-40ee9a` as-is. Use it as reference and port deliberately.
- The prototype’s `voice_session()` correctly sets RLS context, but the caller of that helper must pass a dealer id derived from a verified webhook, never from a query parameter.
