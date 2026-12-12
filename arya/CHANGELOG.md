# Arya's changelog

Newest entries first. One entry per change (or per PR). Keep it short and factual.

## Entry template

```
## YYYY-MM-DD — <short title>
- **Type:** feature | fix | refactor | docs | infra | test
- **Area:** api | web | workers | infra | docs
- **What changed:** one or two sentences.
- **Files:** `path/one`, `path/two`
- **Migration:** none | `apps/api/alembic/versions/00NN_name.py`
- **Tested:** e.g. `make test` (N passed), `npm run typecheck`, checked in browser
- **Links:** PR / commit / upgrade plan in `upgrades/`
- **Notes:** follow-ups, risks
```

---

## 2026-12-12 — E8 Mitra M4: dealer screens + evals
- **Type:** feature
- **Area:** api | web | docs
- **What changed:** Lead detail now shows the WhatsApp thread with Mitra, a "Needs you" badge, Take over / Give back buttons and a "Why this reply?" sheet (intent, documents used, hand-off reason, safety blocks, cost). The profile page has the owner-only Mitra on/off switch and a 7-day metrics card. New eval suites: 33 guard cases and 22 golden chats in en/mr/hi run on the Fake with every test run; `python -m packages.evals.mitra.run --live` runs the chats on Claude.
- **Files:** `apps/api/app/routers/agent.py`, `apps/api/app/services/{mitra_dealer_service,agent_service,lead_service}.py`, `apps/api/app/routers/leads.py`, `apps/api/app/schemas/lead.py`, `apps/api/app/main.py`, `apps/api/tests/{test_mitra_m4,test_mitra_evals}.py`, `packages/evals/mitra/{run.py,golden.json,guard_cases.json}`, `apps/web/src/components/{mitra-panel,mitra-settings,timeline}.tsx`, `apps/web/src/app/(app)/leads/{page,[id]/page}.tsx`, `apps/web/src/app/(app)/profile/page.tsx`, `apps/web/src/lib/types.ts`, `apps/web/src/messages/{en,mr,hi}.json`, `docs/DECISIONS.md`
- **Migration:** none
- **Tested:** pytest as `agrodesk_app`: 216 passed, 0 failed (6 new); eval runner 33/33 guards, 22/22 golden; web `tsc --noEmit` and `next build` pass. Not clicked through in a browser yet.
- **Links:** `upgrades/2026-12-10-e8-mitra-agent.md`
- **Notes:** mr/hi UI strings are machine-drafted. Live evals not run yet (no API key). There is no CI pipeline in the repo, so "runs in CI" means `make test`. The Makefile is protected from remote edits: `eval` / `eval-live` targets still to be added by hand.

## 2026-12-12 — E8 Mitra M3: lead lifecycle
- **Type:** feature
- **Area:** api | workers
- **What changed:** Mitra now moves leads new → contacted → qualified and scores them hot/warm from the facts it collects (timeline events by "agent"); sends a first-reply template to new Facebook/consented leads and up to 2 nudges to silent leads (max 3 automated messages in 5 days, business hours only), then hands off to a human; folds long chats into a rolling summary so each turn sends summary + recent messages. Hand-off tasks made after hours are due at the next opening.
- **Files:** `apps/api/app/services/{mitra_lifecycle,mitra_sequence,agent_service}.py`, `apps/api/app/jobs/{agents,celery_app}.py`, `apps/api/app/core/config.py`, `apps/api/app/models/conversation.py`, `apps/api/alembic/versions/0013_conversation_summary_upto.py`, `packages/agents/mitra/{summary,prompts,graph}.py`, `apps/api/tests/{test_mitra_m3,test_mitra_m2}.py`, `docs/DECISIONS.md`
- **Migration:** `apps/api/alembic/versions/0013_conversation_summary_upto.py`
- **Tested:** pytest as `agrodesk_app` on Postgres 16 + pgvector (copy of the repo): 210 passed, 0 failed (9 new); migration down/up round trip; ruff clean on new files.
- **Links:** `upgrades/2026-12-10-e8-mitra-agent.md`
- **Notes:** Templates `mitra_first_reply`, `mitra_followup_1`, `mitra_followup_2` must be created and approved in the dealer's WhatsApp Business account before turning Mitra on. First-reply consent rule (Facebook lead form or `consent_whatsapp`) needs a legal check.

## 2026-12-12 — E8 Mitra M2: core agent graph
- **Type:** feature
- **Area:** api | workers
- **What changed:** Mitra now classifies each WhatsApp turn, saves stated facts on the lead, hands off price/discount/delivery/complaint/low-confidence/guard trips/LLM errors with a fixed holding reply, and otherwise drafts a KB-grounded reply that passes a code output guard before going to the outbox. Also fixed the KB search float x Decimal bug.
- **Files:** `packages/agents/mitra/{graph,schemas,prompts,guards,texts,__init__}.py`, `apps/api/app/services/agent_service.py`, `apps/api/app/services/kb_service.py`, `apps/api/app/models/lead.py`, `apps/api/app/core/config.py`, `apps/api/alembic/versions/0012_lead_qualification.py`, `apps/api/tests/{test_mitra_graph,test_mitra_m2,test_mitra_m1}.py`, `docs/DECISIONS.md`
- **Migration:** `apps/api/alembic/versions/0012_lead_qualification.py`
- **Tested:** pytest as `agrodesk_app` on Postgres 16 + pgvector (copy of the repo): 201 passed, 0 failed (43 new); migration down/up round trip; ruff clean on new files.
- **Links:** `upgrades/2026-12-10-e8-mitra-agent.md`
- **Notes:** Guard word lists and mr/hi holding texts are machine-drafted: native-speaker review before pilot. Not yet run against the real Claude API.

## 2026-12-10 — E8 Mitra M1: LLM adapter, agent_runs, inbound trigger
- **Type:** feature
- **Area:** api | workers | infra
- **What changed:** Claude + Fake LLM adapter; migration 0011 (agent_runs with RLS, needs_human, agent_enabled, whatsapp lead source); inbound WhatsApp creates/reuses a lead and queues one Mitra run per conversation; `agents` Celery queue runs a LangGraph skeleton; failures hand off to a human.
- **Files:** `packages/channels/llm/*`, `packages/agents/*`, `apps/api/alembic/versions/0011_mitra_agent.py`, `apps/api/app/models/agent_run.py`, `apps/api/app/services/agent_service.py`, `apps/api/app/jobs/agents.py`, `apps/api/app/jobs/celery_app.py`, `apps/api/app/routers/webhooks.py`, `apps/api/app/core/config.py`, `apps/api/app/models/{lead,dealer,__init__}.py`, `apps/api/app/services/lead_service.py`, `apps/api/pyproject.toml`, `apps/api/tests/{conftest,test_llm_adapter,test_mitra_m1}.py`, `docker-compose.yml`, `.env.example`, `docs/DECISIONS.md`
- **Migration:** `apps/api/alembic/versions/0011_mitra_agent.py`
- **Tested:** pytest as `agrodesk_app` on Postgres 16 + pgvector (copy of the repo): 154 passed, 4 failed (pre-existing `test_kb.py`); 22 new tests; migration down/up round trip; ruff clean on new files.
- **Links:** `upgrades/2026-12-10-e8-mitra-agent.md`
- **Notes:** Not yet run on the laptop. Run `pip install -e ".[dev]"`, `make migrate migrate-test`, `make test`. No replies are sent until M2.

## 2026-12-10 — E8 Mitra discovery + draft plan
- **Type:** docs
- **Area:** docs
- **What changed:** Created branch `feat/Mitra-Agent`, read the design docs and channel stubs, wrote a phased plan for Mitra.
- **Files:** `arya/upgrades/2026-12-10-e8-mitra-agent.md`, `arya/PROGRESS.md`, `arya/CONTEXT.md`
- **Migration:** none
- **Tested:** n/a
- **Notes:** No code yet; waiting for approval of the plan and M0 decisions.

## 2026-12-10 — Created arya/ tracking folder
- **Type:** docs
- **Area:** docs
- **What changed:** Added `arya/` with README, CHANGELOG, PROGRESS, CONTEXT and `upgrades/` to track Arya's work.
- **Files:** `arya/*`
- **Migration:** none
- **Tested:** n/a
- **Notes:** CONTEXT.md is seeded from a full read of the repo on 2026-12-10.
