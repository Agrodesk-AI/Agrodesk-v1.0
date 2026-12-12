# Project context (Arya's side)

Snapshot from a full read of the repo on 2026-12-10. Update as things change.

## What Agrodesk is
A two-sided agri platform for India (pilot: one tehsil near Nashik, Maharashtra).
- **Dealer side:** CRM for tractor/equipment dealers: customers, leads with a state machine, tasks, planner, bulk import, WhatsApp gateway, knowledge base + catalogue.
- **Farmer side:** onboarding by location (all-India LGD codes), consented lead routing to nearby dealers, equipment rental exchange, community feed with moderation, trust badges.
- One account per phone can hold several profiles (dealer owner/staff, farmer, later expert).
- Languages: en / mr / hi UI catalogs; onboarding supports 13 languages.

## Stack
| Layer | Tech |
|---|---|
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async) + asyncpg, Alembic |
| DB | Postgres 16 + pgvector, Row Level Security for tenant isolation |
| Jobs | Celery + Redis (worker + beat) |
| Web | Next.js 15 App Router, React 19, TypeScript, Tailwind, shadcn-style UI, next-intl, PWA (manifest + service worker + IndexedDB offline queue) |
| Tests | pytest (+ pytest-asyncio, httpx), Playwright smoke test |
| Lint | ruff (line length 100) |
| CI | GitHub Actions: lint + tests on push/PR |
| Local infra | docker-compose: db (port 5433), redis, web, worker, beat |

## Repo layout
```
apps/api/        FastAPI app
  app/main.py      router wiring + RLS startup check
  app/routers/     HTTP endpoints (auth, me, dealers, users, customers, leads, tasks, imports,
                   webhooks, kb, catalogue, farmer, locations, routing, rentals, community, trust)
  app/services/    business logic, one file per domain
  app/models/      SQLAlchemy models
  app/schemas/     Pydantic request/response schemas
  app/security/    JWT, OTP, phone normalisation, tenant context
  app/jobs/        Celery app + tasks (outbox, planner, routing sweep, trust recompute)
  alembic/versions 0001_init … 0010_trust
  tests/           ~20 test modules incl. cross-tenant isolation
apps/web/        Next.js PWA
  src/app/(app)/   dealer side: today, leads (list/new/import/detail), profile
  src/app/farm/    farmer side: home, buy, rent, community, profile
  src/app/onboarding, (auth)/login
  src/lib/         api client, auth, offline queue, i18n
  src/messages/    en.json, hi.json, mr.json
packages/channels  adapters: whatsapp, sms, embeddings (interface + Fake impls)
packages/agents, core, evals, apps/workers   empty placeholders
infra/postgres/initdb   creates agrodesk_app role
scripts/         bootstrap_admin.py, import_lgd.py
docs/            SYSTEM_DESIGN(_v2).md, DECISIONS.md (ADRs), PROGRESS.md, guides
```

## Rules that matter
- **Two DB roles.** The app, workers and tests connect as `agrodesk_app` (no superuser, no RLS bypass). Only Alembic uses the owner `agrodesk`. Never run tests as the owner: RLS silently turns off. The API refuses to start on an RLS-bypassing role.
- **Cross-tenant reads return 404, not 403.**
- **Vendors sit behind interfaces** (WhatsApp BSP, SMS, embeddings, LLM). LLM is decided: Claude (`LLM_PROVIDER=claude`, key in `ANTHROPIC_API_KEY`). BSP and embeddings still Fake only.
- **Outbox pattern** for outbound messages, with retries and dead-letter.
- **Every feature ships** a migration, service, router, tests, and a PWA screen, then an entry in `docs/PROGRESS.md` and decisions in `docs/DECISIONS.md`.
- Commit style: `feat(f4): ...`, `fix(infra): ...`, `docs: ...`.

## Run locally
`make up` → `make db-roles` (existing volume only) → `cd apps/api && pip install -e ".[dev]"` → `make migrate migrate-test` → `make test` → `python -m scripts.bootstrap_admin "+91…" "Name"`. Web: `cd apps/web && npm install && npm run dev`.

## Known state (2026-12-10)
- Shipped: E0–E7 (dealer CRM, PWA, import, planner, WhatsApp gateway, KB) and F0–F4 (farmer foundation, lead routing, rentals, community, trust).
- `tests/test_kb.py` float*Decimal failures fixed 2026-12-12 (Mitra M2).
- Mitra agent (E8) on branch `feat/Mitra-Agent`; see `upgrades/2026-12-10-e8-mitra-agent.md`. M1 done: LLM adapter (`packages/channels/llm`, Claude + Fake), migration 0011 (`agent_runs`, `leads.needs_human`, `dealers.agent_enabled`), inbound WhatsApp creates a lead and queues a run, `agents` Celery queue, LangGraph skeleton in `packages/agents/mitra`. M2 done 2026-12-12: full graph (guards, understand, qualify, hand-off rules, KB-grounded draft, output guard), replies via outbox, facts in `leads.qualification` (migration 0012). M3 done 2026-12-12: stage/score from facts (`mitra_lifecycle.py`), first-reply + silent-lead sequence beat job (`mitra_sequence.py`, every 60 s), rolling summary (`conversations.summary_upto`, migration 0013), hand-off tasks due at next opening. M4 done 2026-12-12: lead detail WhatsApp thread + take over / give back + "Why this reply?" (`routers/agent.py`, `mitra_dealer_service.py`, `components/mitra-panel.tsx`), owner on/off + metrics on the profile page, evals in `packages/evals/mitra` (`cd apps/api && PYTHONPATH=../.. python -m packages.evals.mitra.run [--live]`). Next: M5 real vendors.
- Not built yet: subsidies, expert Q&A, voice, billing, admin UIs.
- Git remote: `aryaraut13/Agrodesk-v1.0`, branch `main`. The working copy shows ~221 files modified that are only line-ending (CRLF) changes, no content changes.

## Arya's decisions log
Add dated entries here for decisions Arya makes that aren't big enough for `docs/DECISIONS.md`.

| Date | Decision | Why |
|---|---|---|
| 2026-12-10 | Work on Mitra happens on `feat/Mitra-Agent` (branched from local `main`) | Coordinator instruction; keep main clean |
| 2026-12-10 | LLM = Claude, agent runner = LangGraph (Prasad) | M0 decision for Mitra |
| 2026-12-10 | Lead score stays `hot/warm/dead` | Already enforced in DB and lead_service |
| 2026-12-10 | No LangGraph checkpointer in M1; state rebuilt from messages each run | Keeps agent data in RLS tables |
| 2026-12-12 | After hours Mitra replies as usual; hand-off tasks are due at the next opening | Proposed default, Prasad approved M3 with it |
