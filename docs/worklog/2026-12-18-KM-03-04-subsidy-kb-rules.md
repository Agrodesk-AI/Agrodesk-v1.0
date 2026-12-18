# KM-03 + KM-04: Subsidy KB and rules engine

- **Date:** 2026-12-18
- **Who:** Claude Opus 4.6 via Claude Code
- **Branch / PR:** claude/farmer-side-features-b00b25
- **Status:** done

## What was done

- **KM-03** SubsidyScheme model with scope (central/state code), criteria JSONB, sources, dates, is_active flag. Seed data: 5 central schemes (PM-KISAN, PMFBY, KCC, SMAM, PKVY) + 4 Maharashtra schemes. Template pattern in `apps/api/app/data/subsidy_schemes.py` with inline docs on how to add a new state.
- **KM-04** Rules engine in `subsidy_service.py`: evaluates farmer eligibility against scheme criteria (max_land_ha, min_land_ha, states). Returns "likely_eligible", "may_be_eligible", or "check_details". Always includes disclaimer: guidance not approval. API endpoint `GET /v1/farmer/subsidies?land_ha=&category=`.
- Migration 0021 for `subsidy_schemes` table with indexes.
- i18n keys for subsidy guidance UI in en/hi/mr.

## Files changed (main ones)

- `apps/api/app/models/subsidy.py` — new SubsidyScheme model
- `apps/api/app/models/__init__.py` — register SubsidyScheme
- `apps/api/app/data/subsidy_schemes.py` — seed data with state template
- `apps/api/app/data/__init__.py` — new package
- `apps/api/app/services/subsidy_service.py` — rules engine + check_eligibility
- `apps/api/app/schemas/subsidy.py` — Pydantic output schemas
- `apps/api/app/routers/farmer.py` — GET /v1/farmer/subsidies endpoint
- `apps/api/alembic/versions/0021_subsidy_schemes.py` — migration
- `apps/api/app/agent/guards.py` — updated comment re subsidy routing
- `apps/web/src/messages/{en,hi,mr}.json` — subsidy guidance i18n keys

## Decisions made

- Subsidy criteria stored as JSONB, evaluated by Python rules engine — no LLM needed for eligibility check.
- Central schemes have no state filter; state schemes use state_id FK for filtering.
- Dealer agent (Riva) still escalates subsidy questions to humans. Kisan Mitra will use subsidy_service directly.
- "guidance, not approval" wording is hardcoded in GUIDANCE_DISCLAIMER constant and i18n strings.

## Tests run and results

```
No test runner available in worktree (ponytail mode).
```

## Left to do / follow-ups

- Seed the schemes into DB via management command or migration data step
- Add more states beyond Maharashtra (copy the MH_SCHEMES template)
- Native-speaker review of Hindi and Marathi subsidy scheme translations
- Wire subsidy_service into Kisan Mitra chat agent when LLM is connected

## Notes for the next person or agent

- Seed data is in `apps/api/app/data/subsidy_schemes.py` — it's not auto-loaded into DB yet. Create a management command or use `session.add_all([SubsidyScheme(**s) for s in ALL_SCHEMES])`.
- Adding a state: copy the `MH_SCHEMES` list, change scope to the state code (e.g. "UP"), set state_id to match `states.id`, fill in schemes from the state's official agriculture site.
- Migration 0021 must be reviewed before staging.
