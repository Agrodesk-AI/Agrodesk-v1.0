# Agrodesk 1.0 — Instructions for Non-Claude Coding Agents

> Paste this file (or its relevant section) into OpenCode, Ollama, Cursor, Aider, etc.
> Claude Code is the primary agent. This doc helps other agents stay aligned.

---

## 1. Repo Layout

```
Agrodesk 1.0/
├── apps/
│   ├── api/          # FastAPI + SQLAlchemy + Celery (Python 3.12)
│   │   ├── app/
│   │   │   ├── models/       # SQLAlchemy models (30 files)
│   │   │   ├── routers/      # FastAPI route modules (24 files)
│   │   │   ├── schemas/      # Pydantic request/response schemas
│   │   │   ├── agent/        # LangGraph AI agent (lead scoring, drafts, escalation)
│   │   │   ├── core/         # Settings, storage, business-hours, i18n
│   │   │   ├── deps/         # FastAPI dependency injection (auth, tenant, session)
│   │   │   ├── jobs/         # Celery tasks (briefs, sweeps, reminders, routing)
│   │   │   └── security/     # JWT, OTP, phone normalization, RLS tenant context
│   │   ├── alembic/          # DB migrations (19 versions, 0001–0019)
│   │   ├── tests/
│   │   └── pyproject.toml
│   └── web/          # Next.js 15 + React 19 + Tailwind + TanStack Query
│       ├── src/app/(app)/    # App routes (18 pages)
│       └── package.json
├── infra/postgres/initdb/    # DB init scripts (app role, test DB)
├── docker-compose.yml        # db(pgvector), redis, web, worker, beat
├── Makefile                  # up/down/migrate/test/lint/fmt
└── .env.example
```

## 2. Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Docker + Compose | v2+ | Runs all services |
| Python | 3.12+ | API, only if running outside Docker |
| Node.js | 22+ | Web frontend |
| PostgreSQL | 16 + pgvector | Via Docker (`pgvector/pgvector:pg16`) |
| Redis | 7+ | Via Docker |

## 3. First-Time Setup

```bash
# 1. Clone and enter repo
cd "Agrodesk 1.0"

# 2. Copy env files
cp .env.example .env
cp apps/web/.env.example apps/web/.env

# 3. Start infrastructure
make up                  # docker compose up -d
# Wait ~15s for postgres healthy

# 4. Run migrations (uses owner role for DDL)
make migrate             # alembic upgrade head

# 5. Install frontend deps (if running outside Docker)
cd apps/web && npm install

# 6. Start API (outside Docker)
cd apps/api
pip install -e .[dev]
uvicorn app.main:app --reload --port 8000

# 7. Start frontend (outside Docker)
cd apps/web
npm run dev              # localhost:3000
```

**Docker-only mode:** `make up` starts everything — web on :3000, API needs separate uvicorn or add api service to compose.

## 4. Database Rules — CRITICAL

- **Two Postgres roles exist:**
  - `agrodesk` (owner/superuser) — migrations ONLY. Never used by app.
  - `agrodesk_app` (NOSUPERUSER NOBYPASSRLS) — API, workers, tests. RLS enforced.
- **Port:** 5433 (not default 5432)
- **RLS is enforced.** Every query must have tenant context set via `set_tenant_context()`. Without it, queries return empty or fail.
- Never point app code at `MIGRATIONS_DATABASE_URL`.
- Test DB: `agrodesk_test` — migrate separately: `make migrate-test`

## 5. Key Commands

```bash
make up              # Start Docker services
make down            # Stop Docker services
make migrate         # Run Alembic migrations (owner role)
make migrate-test    # Migrate test DB
make test            # Run pytest (app role, test DB)
make lint            # ruff check + format check
make fmt             # ruff autofix + format
```

## 6. API Architecture Patterns

### Auth & Multi-Tenancy
- JWT-based auth. OTP for phone login.
- Every request resolves a `dealer_id` (tenant). RLS filters all queries.
- Dependencies: `get_current_user`, `get_current_farmer`, `get_session_tenant`

### Models
- Base class in `app/models/base.py`. All models have `dealer_id` for RLS.
- Use `session_scope()` for async DB sessions.
- pgvector for embeddings (KB chunks).

### Routers
- Mounted in `app/__init__.py` (or `app/main.py`).
- Each router file = one domain (leads, service, stock, etc.)
- Use Pydantic schemas from `app/schemas/`.

### Background Jobs
- Celery + Redis. Workers process queue `agrodesk`.
- Beat scheduler for periodic tasks (briefs, sweeps, reminders).
- Job definitions in `app/jobs/`.

## 7. Frontend Architecture

- **Next.js 15** with App Router, React 19
- **API proxy:** Next.js rewrites `/api/backend/*` → `http://localhost:8000`
- **State:** TanStack React Query for server state
- **Forms:** react-hook-form + zod validation
- **Styling:** Tailwind CSS + tailwind-merge + clsx
- **Icons:** lucide-react
- **i18n:** next-intl
- **Offline:** IndexedDB via `idb` package

### Page Structure
All app pages under `apps/web/src/app/(app)/`:
- `dashboard/` — dealer dashboard
- `leads/` — lead list, detail, import, new
- `inbox/` — customer conversations
- `service/` — service jobs + job cards
- `stock/` — used equipment listings
- `parts/` — parts inventory
- `today/` — daily view
- `dues/` — payment tracking
- `profile/`, `settings/`

## 8. Code Style Rules

### Python (API)
- **Linter:** ruff (line-length=100)
- **Rules:** E, F, I (isort), UP (pyupgrade), B (bugbear, B008 ignored for FastAPI Depends)
- **Format:** ruff format
- **Types:** mypy (dev dependency)
- Run `make lint` before committing. `make fmt` to autofix.

### TypeScript (Web)
- **Linter:** eslint (next config)
- **Types:** `npm run typecheck` (tsc --noEmit)
- **Format:** follows Next.js/eslint defaults

### General
- Brief code comments on functions/components (user preference).
- No unnecessary abstractions. Keep things flat.
- Match existing patterns in nearby files.

## 9. Adding New Features — Checklist

### New API Endpoint
1. Create/edit router in `apps/api/app/routers/`
2. Add Pydantic schemas in `apps/api/app/schemas/`
3. If new table needed: create model in `apps/api/app/models/`, add to `__init__.py`
4. Generate migration: `cd apps/api && alembic revision --autogenerate -m "description"`
5. Run migration: `make migrate`
6. Register router in app init if new file
7. Add tests in `apps/api/tests/`

### New Frontend Page
1. Create page under `apps/web/src/app/(app)/your-route/page.tsx`
2. Use TanStack Query for data fetching (`useQuery`/`useMutation`)
3. API calls go through `/api/backend/...` (proxied to FastAPI)
4. Use existing components from `apps/web/src/components/`
5. Use `lucide-react` for icons, Tailwind for styling

### New Background Job
1. Add task function in `apps/api/app/jobs/`
2. Register in Celery app
3. If periodic: add beat schedule entry

## 10. Environment Variables

See `.env.example` for full list. Key ones:
- `DATABASE_URL` — app role connection (agrodesk_app)
- `MIGRATIONS_DATABASE_URL` — owner role (agrodesk), migrations only
- `REDIS_URL` — Celery broker + cache
- `JWT_SECRET` — token signing
- `API_URL` / `NEXT_PUBLIC_API_BASE` — frontend API proxy

Vendor integrations (optional, behind interfaces):
- `WHATSAPP_BSP`, `SMS_PROVIDER`, `LLM_PROVIDER`, `EMBEDDING_PROVIDER`
- `LANGFUSE_HOST`, `SENTRY_DSN`, `RAZORPAY_KEY_ID/SECRET`

## 11. Git Conventions

- **Main branch:** `main`
- **Commits:** conventional-ish. `feat:`, `fix:`, `chore:`, etc.
- Run `make lint` before committing — CI will fail otherwise.
- Alembic migrations must be sequential (check last version number).

## 12. Common Gotchas

1. **Port 5433** not 5432 for Postgres (Docker maps 5433→5432).
2. **RLS is real.** Forgetting `set_tenant_context()` = silent empty results.
3. **Two DB roles.** App code NEVER uses the owner/migration URL.
4. **Alembic uses async driver** (asyncpg). Migration env.py handles this.
5. **Frontend proxy:** API calls from browser go `/api/backend/*` → Next.js rewrites → FastAPI.
6. **pgvector extension** must be enabled. Docker image handles this, but manual installs need `CREATE EXTENSION vector`.
7. **Celery queue name:** `agrodesk`. Workers must subscribe to it.

## 13. Money Recovery Agent (In Progress — `feat/money-recovery-agent`)

Automated dues recovery via WhatsApp nudges, smart escalation, and scoring. Reuses existing outbox, task system, and `dues_service` state machine. **No new models, routers, or LangGraph nodes in v1.**

### Architecture Overview

```
Celery beat (daily 9am)
  → sweep_recovery()                    # jobs/recovery.py
    → query open dues with balance > 0
    → recovery_score(due)               # services/recovery_service.py
    → pick_strategy(score, bucket)
    → execute_strategy()
      ├─ nudge (0-30d)    → outbox → WhatsApp template to customer
      ├─ remind (31-60d)  → outbox → firmer template + staff task
      ├─ escalate (61-90d)→ reassign to owner + alert outbox
      └─ flag (90+d)      → mark write_off_candidate for review
    → staff works task via Today list → apply_outcome() (existing)
```

### New Files

| File | Purpose |
|------|---------|
| `apps/api/app/services/recovery_service.py` | `recovery_score()`, `pick_strategy()`, `execute_strategy()` |
| `apps/api/app/jobs/recovery.py` | `sweep_recovery()` Celery beat task |
| `alembic/versions/0020_*.py` | Adds `last_nudge_at`, `nudge_count`, `write_off_candidate` to `customer_dues` |

### Recovery Score (0–100, rules-based)

| Factor | Weight | Detail |
|--------|--------|--------|
| Days overdue | 40% | Linear scale, capped at 90 days |
| Balance/amount ratio | 20% | Higher remaining balance = higher score |
| Broken promises | 20% | Count of promised_on dates that passed without payment |
| Nudge count | 20% | More nudges without response = higher score |

### Strategy Selection

| Ageing Bucket | Strategy | Customer Action | Staff Action |
|---------------|----------|-----------------|--------------|
| 0–30 days | `nudge` | WhatsApp: friendly reminder | None (automated) |
| 31–60 days | `remind` | WhatsApp: firm + payment link | Follow-up task created |
| 61–90 days | `escalate` | None | Reassign to owner + alert |
| 90+ days | `flag` | None | Mark `write_off_candidate` |

### Cooldown Rules

- Min 3 days between nudges to same customer
- Max 2 nudges per bucket before auto-escalation
- Disputed dues (`disputed=True`) skip automated nudges
- Dues with future `promised_on` skip until promise date passes

### WhatsApp Templates (BSP approval required)

| Template Name | Trigger | Variables |
|---------------|---------|-----------|
| `recovery_nudge` | 0-30d overdue | `{customer_name}`, `{amount}`, `{due_date}` |
| `recovery_remind` | 31-60d overdue | `{customer_name}`, `{amount}`, `{days_overdue}` |
| `recovery_escalate_owner` | 61-90d (staff) | `{due_description}`, `{amount}`, `{customer_name}`, `{previous_assignee}` |

### Integration Points

- **Outbox** (`outbox_service.enqueue()`): All WhatsApp messages go through existing outbox pattern
- **Task system** (`dues_service._followup()`): Staff follow-ups use existing Task → Today list
- **State machine** (`dues_service.apply_outcome()`): Outcomes (promised, paid, refused, dispute) unchanged
- **Ageing** (`dues_service.bucket()`): Reuses existing bucket calculation
- **Assignment** (`dues_service._default_assignee()`): Reuses recovery-person-with-fewest-dues logic

### What This Does NOT Include (v1)

- No LangGraph agent node (rules sufficient for v1; upgrade path: add `recovery` node to existing graph)
- No new API endpoints (dashboard `summary()` already shows ageing buckets)
- No frontend changes (Today list + dues page already show everything)
- No ML scoring (rule-based `recovery_score()` mirrors `score_lead()` pattern)
- No payment collection (Agrodesk never collects money — design v1 trade-off)

### Circular Dependency Note

`recovery_service` imports `dues_service` and `outbox_service` (one-way). Does NOT import `service_job_service`. Existing `dues_service ↔ service_job_service` circular dep is not deepened.

---

## 14. Mitra → Riva Rename

The WhatsApp AI agent is renamed from **Mitra** to **Riva**. This is a branding change only — no logic changes.

### Files to Change

| File | What changes |
|------|-------------|
| `apps/api/app/agent/prompts.py` | `PROMPT_VERSION = "riva-v1"`, system prompt "You are Riva" |
| `apps/api/app/agent/graph.py` | Docstring: "Riva's LangGraph" |
| `apps/api/app/agent/tools.py` | Docstring: "Riva's tool allow-list", LeadEvent payload `{"via": "riva"}` |
| `apps/api/app/services/agent_service.py` | Docstring: "Runs Riva for one inbound message" |
| `apps/web/src/lib/types.ts` | `InboxAuthor` keeps `"mitra"` as wire value (DB compat), add comment `// wire: "mitra" = Riva` |
| `apps/web/src/app/(app)/inbox/` | Replace UI-facing strings: `mitraOwned` → `rivaOwned`, `mitraOwns` → `rivaOwns`, etc. |
| `apps/web/src/lib/inbox.ts` | Update comment referencing "Mitra" |
| i18n JSON files | Rename all `mitra*` keys to `riva*` |

### Migration Note

No DB migration needed. The `InboxAuthor` value `"mitra"` stays in the DB wire format (messages table `author` column). Frontend maps it to display name "Riva". The `PROMPT_VERSION` changes to `"riva-v1"` to track the rename in `agent_runs`.

---

## 15. Agent Chatbox — Dealer-to-Agent RAG Chat (Design)

Dealers can chat with any agent through a web chatbox on the agent's profile page. RAG-powered: retrieves from the dealer's knowledge base, LLM drafts reply.

### Requirements

**Functional:**
- Dealer opens `/agents/{agent_type}` page, sees agent profile + chatbox
- Types a question, gets RAG-augmented answer
- Conversation persists within the browser session (not stored server-side in v1)
- Applicable to all 3 dealer agents: Riva (sales), Recovery (dues), Service (workshop)

**Non-functional:**
- Latency: < 5s p95 (single LLM call + pgvector retrieve)
- Auth: existing dealer JWT
- RLS: queries scoped to dealer's KB chunks
- No new models or migrations in v1

### Architecture Overview

```
Dealer browser
  → /agents/riva (or /recovery, /service)
  → ChatBox component (message list + input)
  → POST /v1/agent-chat { agent_type, message, history[] }
    → auth (get_current_user)
    → chat_service.answer()
      ├─ select system_prompt by agent_type
      ├─ kb_service.search(query) → pgvector cosine retrieval
      └─ llm.complete_json(system, messages + kb_snippets)
    → { reply, sources[] }
```

### New Files

| File | Purpose |
|------|---------|
| `apps/api/app/routers/agent_chat.py` | `POST /v1/agent-chat` endpoint |
| `apps/api/app/services/chat_service.py` | `answer()` — prompt selection, KB retrieve, LLM call |
| `apps/api/app/agent/chat_prompts.py` | System prompt templates per agent_type |
| `apps/web/src/app/(app)/agents/[type]/page.tsx` | Agent profile page + chatbox |
| `apps/web/src/components/chat-box.tsx` | Reusable chatbox component |

### API Contract

```
POST /v1/agent-chat
Authorization: Bearer <dealer_jwt>

Request:
{
  "agent_type": "riva" | "recovery" | "service",
  "message": "What HP options are available for Mahindra?",
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}

Response:
{
  "reply": "Mahindra tractors are available in 30-75 HP range...",
  "sources": [
    {"title": "Mahindra Catalogue", "chunk_id": "..."}
  ],
  "model": "cheap|strong"
}
```

### Agent Prompt Registry

Each agent_type maps to a system prompt + KB scope:

| Agent | System Prompt Focus | KB Scope |
|-------|-------------------|----------|
| `riva` | Sales, product questions, pricing guidance | Product catalogue, brochures, specs |
| `recovery` | Dues policy, payment terms, follow-up procedures | Payment policies, recovery SOPs |
| `service` | Workshop procedures, parts availability, job status | Service manuals, parts catalogue |

### chat_service.answer() Logic

```python
async def answer(session, dealer, agent_type, message, history):
    # 1. Retrieve KB chunks
    hits = await kb_service.search(session, query=message, k=4)
    kb_snippets = [h["text"] for h in hits]

    # 2. Select agent prompt
    system = CHAT_PROMPTS[agent_type](
        dealer_name=dealer.name,
        language=dealer.default_language,
        kb_snippets=kb_snippets,
    )

    # 3. Choose model (same logic as Riva graph)
    top = max((h["score"] for h in hits), default=0.0)
    model = choose_model(top)

    # 4. LLM call
    res = await llm.complete_json(
        model=model,
        system=system,
        messages=history + [{"role": "user", "content": message}],
        schema=CHAT_SCHEMA,
    )

    return {
        "reply": res.data["reply"],
        "sources": [{"title": h["title"], "chunk_id": h["chunk_id"]} for h in hits[:3]],
        "model": model,
    }
```

### Frontend: ChatBox Component

- State: `messages[]` in React state (session-only, cleared on page leave)
- Input: text field + send button
- Display: message bubbles (user right-aligned, agent left-aligned)
- Loading: skeleton bubble while waiting for API
- Sources: collapsible "Sources" section under agent replies
- Uses TanStack `useMutation` for the POST call

### Guards (Dealer Chat vs Customer WhatsApp)

| Guard | WhatsApp (Riva graph) | Chatbox |
|-------|----------------------|---------|
| Opt-out check | Yes (customer privacy) | No (dealer is the user) |
| Injection guard | Yes (untrusted input) | Light (dealer is trusted, but still sanitize) |
| Output guard | Yes (price/discount/delivery) | No (dealer can see pricing info) |
| Lead scoring | Yes | No |
| Task creation | Yes | No |
| Outbox/WhatsApp | Yes | No (direct HTTP response) |

The chatbox path is simpler: no guards, no side effects, no outbox. Retrieve + LLM + respond.

### What This Does NOT Include (v1)

- No persistent server-side chat history (browser session only)
- No streaming responses (full response in one shot; upgrade path: SSE)
- No agent-specific KB tagging (all KB chunks visible to all agents; upgrade: `kb_documents.agent_scope` column)
- No file upload in chatbox
- No agent avatar/branding customization

### Dependency Map

```
agent_chat.py (router)
  → chat_service.py
    → kb_service.search()     (existing, one-way)
    → chat_prompts.py         (new, pure functions)
    → packages.llm            (existing)
    → agent/graph.choose_model() (existing, reuse)
```

No circular dependencies. `chat_service` does NOT import `agent_service` or `graph.py` — only reuses `choose_model()` and `kb_service`.

---

*Last updated: 2026-12-16 — Migration count: 20 (0001–0020), API routers: 24, Web pages: 18, Recovery agent: committed, Riva rename + Chatbox: designed*
