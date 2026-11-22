# PROGRESS

## Status (2026-11-21)
- Epic E0 scaffold created: monorepo layout, docker-compose (Postgres 16 + pgvector, Redis), Makefile, CI, API health endpoint + test.
- Verified (Python 3.13, cloud workspace): ruff lint + format clean, pytest 1 passed.
- Not verified: `make up` (Docker not available in the Cowork VM; run on your Windows machine with Docker Desktop).

## Done
- E8 shipped: Mitra lead agent on WhatsApp — LangGraph (guard_input → retrieve → draft → guard_output → respond/handoff), code-level guards, tool allow-list, `agent_runs` audit rows, per-dealer + global kill switch, Celery dispatch + sweep. LLM is the Fake provider until a vendor is chosen. 86/86 backend tests green (run against pgvector Postgres as a non-superuser role so RLS is enforced); also fixed an E7 `kb_service.search` Decimal bug.
- E7 shipped: Knowledge base + catalogue — chunk + embed + hybrid search (Python cosine over JSONB vectors), shared/dealer scoping via RLS, expired-offer filter. 70/70 backend tests green.
- E6 shipped: WhatsApp gateway — conversations, messages, outbox with RLS; BSP adapter interface + Fake impl; signed webhook with replay guard; outbox worker with 1m→5m→15m→1h→4h→24h retry schedule and dead-letter. 59/59 backend tests green.
- E5 shipped: Planner with Celery beat (generate_tasks_for_due nightly, check_stale_leads daily, emit_overdue_alerts hourly), suggested-next-date rules, outcome reschedules lead + task. 46/46 backend tests green.
- E4 shipped: POST /v1/leads/import (CSV + XLSX) with per-row validation, duplicate policies, dry-run, and error report. Frontend 3-step wizard at /leads/import. 38/38 backend tests green.
- E3.1 shipped: offline write queue (IndexedDB) + next-intl en/mr/hi catalogs + Playwright smoke test scaffold. Build passes, typecheck clean, 7 routes.
- E3 shipped: Next.js 15 PWA shell + auth + Today's Tasks + Leads list + Quick Add + Lead detail with timeline + transitions.
- E2 shipped: customers + leads core API with state machine + event log (27/27 tests pass).
- E1 shipped: auth, tenancy with RLS, cross-tenant test green.
- docs/SYSTEM_DESIGN.md written — MVP architecture, data flow, trade-offs, scale plan, assumptions.

## Next
- Run `make up` locally with Docker Desktop to finish E0 "done when".
- Put `AGRODESK_PROJECT.md` at repo root (copy from the Claude Project).
- Marathi / Hindi translations are machine-authored; book a native-speaker pass on src/messages/{mr,hi}.json before pilot.
- Run `npm run e2e:install && E2E_OWNER_FIXED_CODE=... npm run e2e` locally once a dev user is seeded, to verify the Playwright smoke test.
- Marathi + Hindi opt-out phrases are first-pass; book a native-speaker review before pilot (`packages/channels/whatsapp/../message_service.py OPT_OUT_DEVANAGARI`).
- Pick a BSP: Gupshup / Interakt / WATI / WhatsApp Cloud API. Start the business-account application on day 1 (open decision L.3-1).
- Pick an embedding provider (OpenAI / Voyage / Cohere / self-hosted) and benchmark Marathi + Hindi retrieval before Mitra goes live.
- At > ~10k chunks for a single dealer, migrate kb_chunks.embedding from JSONB to pgvector `vector(384)` and switch kb_service.search to SQL cosine (`<=>`).
- E8 follow-ups: pick a real LLM provider + implement `LLMProvider` (set `LLM_PROVIDER`, `AGENT_MODEL_*`); add an endpoint/UI action for staff to clear `leads.needs_human` (Mitra stays silent until then); surface handoff tasks + "Why this reply?" (agent_runs.trace) in the PWA; native-speaker review of guard keyword lists; eval set in docs/eval/ before pilot.
- Tests need a non-superuser DB role to exercise RLS: migrate as superuser, then `TEST_DATABASE_URL=postgresql+asyncpg://<non-superuser>@localhost:5433/<db> pytest` (pgvector container).
- On your Windows machine: install Python 3.12+, `make up`, `cd apps/api && pip install -e ".[dev]" && alembic upgrade head && pytest`, then `python -m scripts.bootstrap_admin "+91<your-phone>" "Prasad"` to create the first platform admin.

## Human tasks (start day 1, in parallel)
- [ ] Apply for WhatsApp BSP account and submit templates
- [ ] Start baseline measurement (docs/baseline-sheet.md)
- [ ] Book farmer and dealer interviews (docs/interview-guides.md)
- [ ] Start collecting consented call recordings / voice notes for evals

## Blockers
- Decision needed: fate of the existing agrodesk.xyz voice agent (retire / reuse for E13 / keep separate).
- Timeline target not set (brief says 16 weeks; team wants faster).
