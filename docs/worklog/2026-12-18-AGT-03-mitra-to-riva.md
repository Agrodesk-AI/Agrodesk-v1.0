# AGT-03: Rename Mitra → Riva

- **Date:** 2026-12-18
- **Who:** Claude (Claude Code)
- **Branch / PR:** claude/farmer-side-features-b00b25
- **Status:** done

## What was done

- Renamed dealer agent from "Mitra" to "Riva" across the entire codebase.
- Prompt version bumped: `mitra-v1` → `riva-v1`.
- Config model names: `mitra-cheap`/`mitra-strong` → `riva-cheap`/`riva-strong`.
- Wire Author type value: `"mitra"` → `"riva"` (no production data yet).
- i18n: en/hi/mr all updated. Hindi/Marathi use "रीवा".
- "Kisan Mitra" (farmer assistant) left unchanged — only the dealer agent was renamed.

## Files changed (main ones)

- `apps/api/app/agent/prompts.py` — prompt version + system prompt persona
- `apps/api/app/agent/graph.py`, `tools.py`, `guards.py` — docstrings, comments, payload
- `apps/api/app/core/config.py` — model names
- `apps/api/app/schemas/inbox.py` — Author literal type
- `apps/api/app/services/inbox_service.py` — author resolution, comments
- `apps/api/app/services/agent_service.py`, `stock_match_service.py` — docstrings
- `apps/api/app/schemas/dashboard.py` — comment
- `apps/api/app/models/agent_run.py` — docstring
- `apps/api/alembic/versions/0015_agent.py` — migration docstring
- `apps/api/tests/test_agent.py`, `test_inbox.py`, `test_outbox.py` — test names, assertions, fixtures
- `apps/web/src/lib/types.ts`, `inbox.ts` — TypeScript types, comments
- `apps/web/src/app/(app)/inbox/`, `leads/`, `layout.tsx` — component references
- `apps/web/src/messages/en.json`, `hi.json`, `mr.json` — all i18n keys and values

## Decisions made

- Wire value changed (`"mitra"` → `"riva"`) since no production DB exists yet. Added to DECISIONS.md.

## Tests run and results

```
Mechanical rename — grep confirms zero remaining standalone "Mitra" references (excluding "Kisan Mitra").
```

## Left to do / follow-ups

- Eval run with riva-v1 prompt (once eval harness is ready, KM-07/KM-08).

## Notes for the next person or agent

- Any new code referencing the dealer agent should use "Riva" / "riva", never "Mitra".
- "Kisan Mitra" is the farmer-facing assistant and keeps its name.
