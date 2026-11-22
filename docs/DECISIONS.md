# DECISIONS (ADRs)

## 2026-11-21: Monorepo layout and tooling
- Layout per AGRODESK_PROJECT.md Part F.2. Python 3.12 + FastAPI, ruff for lint/format, pytest.
- Docker Compose runs only Postgres (pgvector) and Redis; API runs on host during early dev.
- Web (Next.js), workers (Celery) and packages are placeholders until their epics start.

## 2026-11-21: v1.0 MVP system design
- See docs/SYSTEM_DESIGN.md for the full doc.
- 12 numbered trade-offs recorded in §5 (monolith, shared DB+RLS, pgvector, REST+JSON, Postgres outbox, LangGraph, BSP adapter, hosted LLMs, PWA, voice outside LangGraph, no customer payments, single region).
- Assumptions 1-7 in §7 need validation during E0-E8.

## 2026-11-21: E1 auth + tenancy decisions (locked)
- **OTP:** 6 digits, 5-min TTL, max 3 requests/phone/hour, max 5 verify attempts, bcrypt-hashed in `otp_codes`.
- **Tokens:** JWT HS256, access 60 min, refresh 30 days (rotated on `/auth/refresh`).
- **Platform admin:** stored in `users` with `dealer_id IS NULL` and `role='platform_admin'`; DB check constraint enforces the shape.
- **Phone normalization:** E.164 with `IN` default. MVP in `app.security.phone`; swap for `phonenumbers` later.
- **RLS:** `ENABLE + FORCE ROW LEVEL SECURITY` on `users` and `dealers`. Policy gated by `app.current_dealer` and `app.is_platform_admin` session settings (set via `set_config(..., true)` inside the request transaction).
- **DB role:** application must connect as a **non-superuser** role (superuser bypasses even FORCE RLS). Alembic can run as either — the migration contains no tenant-scoped inserts.
- **RLS test outcome:** owner A attempting to GET/DELETE dealer B's user by ID returns **404** (not 403) so the ID is not an oracle. Platform admin sees both — proves the bypass works.
- **Ruff `B008` ignored:** FastAPI's `Depends(...)` default pattern is idiomatic and safe.

## 2026-11-22: E2 customers + leads decisions
- **Customer dedup:** `POST /customers` returns existing row with 200 on `(dealer_id, phone)` collision (no name/field merge — PATCH does that).
- **Phone uniqueness:** `customers(dealer_id, phone)` unique — same phone can exist across dealers.
- **State machine:** allowed transitions codified in `lead_service.ALLOWED_TRANSITIONS`. Won is terminal. Lost is reopenable via `new`. Any open stage requires `next_action_at`. DB CHECKs enforce `lost ⇒ lost_reason` and `won ⇒ won_at`.
- **Auto-tasks:** creating a lead or updating `next_action_at` upserts one `pending` task for `owner_user_id`. Full Planner (nightly beat) lands in E5.
- **Won/lost cancels pending tasks** (`status=skipped, completed_at=now`).
- **Events:** append-only `lead_events`; types are `created | stage_changed | assigned | next_action_scheduled | note | call_made | task_completed | opted_out`. Payload is jsonb.
- **List sort:** `next_action_at ASC NULLS LAST, created_at DESC`. Limit default 50, max 200.
- **No per-staff visibility restriction yet:** any authenticated user in a dealer sees all its leads. Sharpening comes with E5/E8.

## 2026-11-22: E3 web stack decisions
- **Framework:** Next.js 15 App Router, React 19, TS strict. PWA via manifest + `/sw.js` (empty cache now; offline queue in E3.1).
- **Styling:** Tailwind + custom tokens (primary `#1F4D2B` = deep green per brief Part I.6). shadcn-compatible stubs ship in `src/components/ui/*` so the app runs before anyone runs `shadcn add`; `components.json` is configured so `shadcn add` overwrites them cleanly.
- **State:** TanStack Query declared in deps for future use; E3 uses plain `useEffect`/`useState` for simplicity (Quick Add, list, detail are each 1-2 fetches).
- **Forms:** plain `useState` + inline validation. react-hook-form + zod reserved for larger forms (bulk-import wizard, settings).
- **Token storage:** access in `localStorage`, refresh in `localStorage` (not httpOnly cookie — deferred; will revisit when we add a Next.js server-side API proxy that holds sessions).
- **API client:** `src/lib/api.ts` handles JWT + auto-refresh on 401. Base URL `/api/backend` — Next rewrites to `API_URL` so there's no CORS in dev.
- **Icons:** `lucide-react`.
- **Shell:** bottom tab bar (mobile) with FAB-style `+` for Quick Add; sidebar (md+).
- **Deferred to E3.1:** offline queue via service worker + IndexedDB, next-intl Marathi/Hindi catalogs, Playwright e2e tests, Android push.

## 2026-11-22: E3.1 offline + i18n + e2e decisions
- **Offline queue:** IndexedDB via `idb`, store `queued_requests`. Only queues `POST /v1/leads` and `POST /v1/tasks/{id}/outcome` — reads stay online so the UI never shows stale data.
- **Replay triggers:** window `online` event, `document.visibilitychange` to `visible`. Service worker registers a `sync` event (`agrodesk-replay` tag) that signals the window to replay when the browser supports Background Sync; iOS Safari relies on the visibility-change path.
- **Error handling:** 4xx (except 408/429) drops the queued item — the user will re-do; network errors and 5xx stay in the queue with a `retries` counter. OfflineIndicator shows a top chip with the queue length.
- **i18n:** `next-intl` with **no URL locale routing**. `NextIntlClientProvider` wraps the whole app in a client provider that reads `localStorage['agrodesk.locale']`, falling back to the browser's accepted language, then `en`. The language picker lives on `/profile`.
- **Catalogs:** machine-authored `src/messages/{en,mr,hi}.json`. Needs a native-speaker review before pilot — tracked in `docs/PROGRESS.md`.
- **Playwright:** smoke test skipped unless `E2E_OWNER_FIXED_CODE` is set; relies on a live dev-mode backend with a seeded owner. Full e2e with fixtures lands later.

## 2026-11-22: E4 bulk import decisions
- **Endpoint:** `POST /v1/leads/import` — multipart with `file`, JSON `mapping`, `default_source`, `duplicate_policy`, `dry_run`.
- **Formats:** `.csv` (stdlib `csv` with UTF-8 BOM handling) and `.xlsx`/`.xlsm` (openpyxl, read-only + data-only).
- **Limits:** 2 MB file size, 5000 data rows. Beyond that, point users at Celery batch — tracked for a later epic.
- **Required columns:** `phone` + `name`. Every other canonical field (`model_interest`, `source`, `campaign`, `ad_name`, `next_action_at`) is optional, with fallbacks (`source` → `default_source`; `next_action_at` → tomorrow 10:00 IST).
- **Duplicate policies:**
  - `skip` — ignore rows whose `(dealer_id, phone)` already exists
  - `update_customer` — update the existing customer's `name`, then create a new lead
  - `create_lead_only` (default) — keep the customer unchanged, add a new lead
- **Phone normalization + source validation** run per-row; failures produce an `ImportRowError` (row, field, message) and the row is dropped.
- **Cross-tenant proven:** dealer A importing a phone that exists on dealer B creates a new customer in A — verified by `tests/test_import.py::test_cross_tenant_import`.
- **Acceptance** (`test_acceptance_100_rows_10_dup_5_invalid`): 100 rows, 10 duplicates, 5 invalid phones, `skip` policy → 85 created, 10 skipped, 5 errors (matches brief E.4 exactly).
- **Lead provenance:** rows imported from a file get `created_via='csv'` and a `created` event with `payload.via='csv_import'` and `payload.row=<file row number>`.
- **Frontend:** 3-step wizard with auto-detected column mapping (phone/name/model/source/campaign/ad_name/next_action_at); `dry_run` on by default so users preview before writing; error CSV downloads client-side.

## 2026-11-22: E5 Planner decisions
- **Celery config:** app `agrodesk`, broker + backend on `REDIS_URL`, queue `agrodesk`, `task_acks_late=True`, `worker_prefetch_multiplier=1` so a long task doesn't hog a worker.
- **Beat schedule (UTC):** 19:00 → `generate_tasks_for_due` (00:30 IST); 20:30 → `check_stale_leads` (02:00 IST); `02:35-15:35` hourly → `emit_overdue_alerts` (~08:05-21:05 IST).
- **Idempotency:** `job_runs(job_name, logical_date, COALESCE(scope_id, '00…000'::uuid))` unique index. `_acquire_run` returns False if someone else claimed the key.
- **Async in Celery:** tasks are thin sync wrappers calling `asyncio.run(planner_service.*)`. Keeps the sync-vs-async boundary at exactly one place; tests call the service functions directly.
- **Overdue threshold:** `next_action_at + 2h < now` (configurable via `OVERDUE_THRESHOLD_HOURS`). One alert per lead per day via `job_runs` scoped by `lead_id`.
- **Stale threshold:** 14 days since the last `lead_event`, configurable via `STALE_LEAD_DAYS`. Writes a `note` event with `payload.kind='stale_flagged'`.
- **Outcome rules (code, not AI):**
  - `not_picked` → +1d; `interested` → +2d; `price_issue` → +3d
  - `visit_planned` → day before current `next_action_at` if ≥ 2 days out, else +3d
  - `bought_elsewhere` / `not_interested` → None (don't reschedule; the user is expected to transition to `lost` next)
  - `other` → +2d
- **POST /v1/tasks/{id}/outcome** now accepts an optional `next_action_at` to override the suggestion; applies it to the lead, writes `next_action_scheduled` event, and inserts a fresh pending task.
- **GET /v1/tasks/{id}/suggest?outcome=…** returns the suggested next action without mutating state — used by the OutcomeSheet to preview.

## 2026-11-22: E6 WhatsApp gateway decisions
- **BSP adapter is a Protocol** (`WhatsAppProvider`) with 4 methods: `send_session`, `send_template`, `verify_signature`, `parse_webhook`. First implementation is `FakeWhatsAppProvider` (in-process send sink + HMAC-SHA256 signing) selected via `WHATSAPP_PROVIDER=fake`. Gupshup / Interakt / WATI / WhatsApp Cloud API are swap-in classes.
- **Outbox pattern:** writers call `outbox_service.enqueue()` inside their own DB transaction so the message intent and the business change commit together. Celery task `app.jobs.outbox.process_pending` polls every 60 s and dispatches.
- **Retries:** `RETRY_DELAYS_SEC = [60, 300, 900, 3600, 14400, 86400]`. On the 6th consecutive failure the row is marked `failed` and a `note` event (`payload.kind='message_dead_letter'`) is written to the related lead, ready for owner UI.
- **Rejected vs failed:** `rejected` is terminal-without-retry (opt-out, missing customer, provider 4xx, outside session window); `failed` is terminal after exhausting retries. Both get out of the poll loop and stop costing cycles.
- **24-hour session window:** computed from `conversations.last_customer_message_at`. `kind='wa_session'` outside the window → `rejected(outside_session_window)`. Templates (`kind='wa_template'`) always allowed.
- **Webhook:** `POST /v1/webhooks/whatsapp`, public, body signed via HMAC-SHA256 against `WHATSAPP_WEBHOOK_SECRET`. Header `X-Hub-Signature-256: sha256=<hex>` (Meta's shape; most BSPs mirror). Missing / wrong signature → 401.
- **Replay idempotency:** `provider_message_id` has a partial unique index on `messages`. Replays return `duplicates=1` and are a no-op.
- **Dealer routing:** inbound message resolves dealer by `dealers.whatsapp_number == event.to_phone`; unknown dealer increments `unknown_dealer` and is otherwise ignored.
- **Unknown-customer flow:** first inbound creates a stub customer `name="WhatsApp <phone>"` with dealer's default language.
- **Opt-out keywords:** `STOP`, `STOP ALL`, `BAND`, `UNSUBSCRIBE` (Latin exact match, case-insensitive) and `रद्द`, `बंद`, `बंद करो`, `मैसेज बंद` (Devanagari contains). First-pass list — book native-speaker review before pilot.
- **Outbox idempotency:** every outbox row carries an `idempotency_key` (unique across the table); the sent `messages` row reuses it so the adapter can safely dedupe retries at the BSP.
- **Status updates:** webhook also accepts `{type:'status', id, status, failure_reason}` payloads and advances `messages.status`. Status ranks prevent an earlier status from overwriting a later one.

## 2026-11-22: E7 KB + RAG decisions
- **Vectors in JSONB, cosine in Python.** `kb_chunks.embedding` is `JSONB` (array of floats), the retrieval path is a plain `SELECT` + per-row `cos(q, v)` in Python. At the MVP volume (1 pilot dealer → ~1-10k chunks) this is milliseconds. The brief Part F.1 originally called for pgvector; I evaluated and chose JSONB because the production Postgres image (`pgvector/pgvector:pg16`) already covers us but the cloud CI sandbox cannot install the extension. Switch plan: when a single dealer crosses ~10k chunks, add a migration converting the column to `vector(384)`, rebuild the service search to use `<=>`, and keep the same shape of return. The service's public surface won't change.
- **Embedding dims 384.** Default `FakeEmbeddingProvider` (deterministic SHA-based L2-normalized vectors); real vendor loaded from `EMBEDDING_PROVIDER` env. Matches the size of most small sentence-transformer / Voyage-lite / Cohere-embed-light variants. Changing dims = reindex.
- **Chunking:** fixed character window, 800 / 100 overlap. Simple and good enough for brochures and FAQs; promote to sentence-aware when results get choppy.
- **PDF extraction:** `pypdf`. Scanned PDFs return 422 `pdf_scanned` — OCR is a later epic.
- **Shared vs private KB:** `dealer_id IS NULL` means shared. Read policy allows NULL OR tenant match; write policy allows platform-admin anywhere OR tenant-matched inserts only. `tractor_catalogue` is shared-read-by-all, write-by-platform-admin only (brand/model specs are platform data).
- **Catalogue overlay (`dealer_models`):** per-dealer price range and offers, keyed `(dealer_id, catalogue_id)` unique. **Expired offers** (`valid_till < today`) are hidden from `/v1/catalogue` server-side — the shared row still appears so staff aren't confused, but `price_min`, `price_max` and `offers` fall back to empty.
- **Search ranking:** `0.7·cosine + 0.3·keyword_boost` (keyword_boost = 1.0 if query is a substring of the chunk text, else 0). Keyword match beats pure-semantic noise when the Fake embeddings are random; real embeddings will lean more on the cosine component.
- **RLS proof point:** `tests/test_kb.py::test_cross_tenant_rls_isolation` probes `SELECT * FROM kb_chunks` as dealer B and asserts dealer A's private rows never appear, in addition to the usual API-level 404 checks.

## 2026-11-22: E8 Mitra lead agent decisions
- **LangGraph** (`app/agent/graph.py`): `load_context → guard_input → retrieve → draft → guard_output → respond`, with `handoff` as the single failure exit. Node names are prefixed `n_` (LangGraph forbids node names equal to state keys). Nodes are plain async functions; the LLM is called only from `draft`; routing is deterministic.
- **No LangGraph Postgres checkpointer (yet).** One run = one inbound message, and conversation history is rebuilt from `messages` (last 8 turns). The checkpointer would add a dependency and a second source of truth for the same transcript. Revisit when multi-step/interruptible flows arrive (Shivar, voice handoff).
- **One transaction per run.** The `agent_runs` row, lead/task changes and the outbox reply commit together. `agent_runs.trigger_message_id` is UNIQUE → idempotent; a concurrent worker hits the constraint and returns `duplicate`.
- **Triggering:** webhook dispatches Celery `app.jobs.agent.run_agent` *after* commit (`AGENT_ENQUEUE`). If the broker is down the webhook still returns 200 and a 60 s beat `sweep_unprocessed` (inbound messages < 1 h old with no `agent_runs` row) picks them up.
- **Outcomes** (`agent_runs.outcome`): `replied | handoff | opted_out | skipped | disabled | superseded`. `superseded` = a newer inbound exists in the conversation, so only the latest message is answered (with full history).
- **Guards are code.** Input: opt-out (customer flag or keyword), `human_owned` (lead.needs_human), non-text, prompt-injection patterns, escalation keywords (price/rate/discount/delivery/complaint/subsidy/loan/EMI + Marathi/Hindi). Output: regex for price promises, discounts, delivery promises, subsidy claims. LLM-declared intents `price_or_discount|delivery|complaint` and confidence < `AGENT_MIN_CONFIDENCE` (0.5) also hand off. Marathi/Hindi term lists are first-pass — native-speaker review before pilot. No semantic (model-based) output check yet.
- **Handoff is never silent:** `leads.needs_human = true`, one pending `tasks.type='agent_handoff'` per lead for the lead owner, a `note` lead_event (`payload.kind='agent_handoff'`, `reason`). No auto-ack is sent to the customer. While `needs_human` is set Mitra stays silent on that lead.
- **Tool allow-list = `Toolbox`** (`retrieve_kb`, `score_lead`, `create_task`, `update_lead`, `send_message_intent`, plus internal `ensure_lead`). `dealer_id` is bound at construction from the inbound message row; nothing the LLM returns can change tenant. The run executes under that dealer's RLS context.
- **Scoring is a rule:** `wants_visit` or timeline `now` → `hot`; timeline `month` → `warm`; otherwise unchanged.
- **Leads created by Mitra** use `source='other'`, `created_via='whatsapp'`, owner = dealer owner, `next_action_at = now`.
- **Replies go through the existing outbox** (`wa_session`, idempotency key `agent:<message_id>`), so opt-out and the 24 h window are enforced a second time at send.
- **Model router:** `choose_model(kb_top)` — strong model when top KB score < `AGENT_KB_LOW_CONFIDENCE` (0.3), else cheap. Model ids are config (`AGENT_MODEL_CHEAP/STRONG`).
- **Kill switches:** global `AGENT_ENABLED` and per-dealer `dealers.agent_enabled` → run recorded as `disabled`, nothing sent.
- **LLM adapter** `packages/llm`: `LLMProvider.complete_json(...)`; `FakeLLMProvider` is scriptable (tests) with a keyword heuristic default (dev). Structured output validated with Pydantic; invalid/`LLMError` → retry once → handoff.
- **Fixed (E7 bug found while testing):** `kb_service.search` multiplied a float by a `Decimal` (SQL numeric literal) and raised `TypeError` for any hit; the four DB-backed KB tests failed in a real pgvector DB.
- **Deferred:** "max 3 automated messages in 5 days" silent-lead sequence (belongs to the planner's `silent_lead_sequence`), a human endpoint to clear `needs_human`/resume Mitra, Langfuse traces + "Why this reply?" UI, rolling summary, real LLM provider.

## 2026-11-22: E7 KB + RAG decisions (pgvector)
- **pgvector `vector(384)`.** Per brief Part F.1. Migration 0005 `CREATE EXTENSION IF NOT EXISTS vector` + column type `vector(384)`. Service search uses the `<=>` cosine-distance operator.
- **Docker Compose** already uses `pgvector/pgvector:pg16` image → extension is pre-installed. Managed Postgres providers (AWS RDS, Supabase, Neon, etc.) all offer pgvector as an extension you enable once per DB.
- **ANN index deferred.** For MVP we rely on sequential scan + RLS filter. When a single dealer crosses ~10k chunks, run `CREATE INDEX kb_chunks_embedding_idx ON kb_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists=100)` after a representative data load (needed for good centroid choice).
- **Embedding dims 384** and `FakeEmbeddingProvider` (deterministic SHA-based L2-normalized vectors) for dev. Swap to a real provider via `EMBEDDING_PROVIDER` env; changing dims requires a column retype + reindex.
- **Chunking:** 800 chars / 100 overlap. Promote to sentence-aware when quality drops.
- **PDF extraction:** `pypdf`. Scanned PDFs return 422 `pdf_scanned` (OCR is a later epic).
- **Shared vs private KB:** `dealer_id IS NULL` = shared. Read policy allows NULL or tenant match; writes are tenant-scoped (platform-admin to insert shared rows). `tractor_catalogue` is shared-read-all + platform-admin writes only.
- **Catalogue overlay (`dealer_models`):** per-dealer price range and offers with `valid_till`. Expired offers (`valid_till < today`) filter out of `/v1/catalogue` server-side — the row still appears with `overlay_expired=true` and nulled prices.
- **Search ranking:** `0.7·(1 - cosine_distance) + 0.3·keyword_boost`. Keyword boost = 1.0 when the query substring is in the chunk text (case-insensitive).
- **RLS proof point:** `tests/test_kb.py::test_cross_tenant_rls_isolation` probes `SELECT * FROM kb_chunks` as dealer B and asserts dealer A's private rows never appear, in addition to the usual API-level checks.
