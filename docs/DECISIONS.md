# DECISIONS (ADRs)

## 2026-12-18: Dealer agent renamed Mitra → Riva
- Wire value for Author type changed from `"mitra"` to `"riva"`. No production data exists yet so no migration needed.
- Prompt version bumped from `mitra-v1` to `riva-v1`. Config model names from `mitra-cheap`/`mitra-strong` to `riva-cheap`/`riva-strong`.
- "Kisan Mitra" (farmer assistant) name is unchanged.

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

## 2026-11-29: D14 Open Graph preview for stock share links
- **Server-side metadata**: split `/s/[token]/page.tsx` into server page (generateMetadata) + client component (_listing.tsx). Server fetches listing from `API_URL` to populate og:title, og:description, og:image.
- **Photo as OG image**: first stock photo URL served directly from API. In production, `API_URL` must be publicly reachable for WhatsApp crawlers.
- **Graceful fallback**: if API fetch fails, returns plain "Agrodesk" title — page still renders client-side.

## 2026-11-29: D15 Job card PDF download
- **fpdf2 over weasyprint/reportlab**: lightweight, no system font dependencies, ~200 KB wheel. Built-in Helvetica covers Latin text (dealer names, models, numbers).
- **₹ → "Rs."**: Helvetica lacks the ₹ glyph; substituting "Rs." avoids bundling a Unicode font for a single character.
- **Endpoint returns bytes**: `GET /v1/service/jobs/{id}/card.pdf` streams PDF as `application/pdf` with `Content-Disposition: attachment`. No temp files on disk.
- **PWA download**: button fetches via `apiRaw` (authenticated), creates a Blob URL and triggers a click-download. No server-side PDF caching.

## 2026-11-29: D16 Parts inventory
- **Separate table, not part of service_job_lines**: `parts_inventory` has its own lifecycle (stock levels, reorder points, cost price) independent of job cards. Job card lines reference parts by `part_no` match, not FK.
- **Soft deduction**: auto-deduct on `add_line` when part_no matches and qty is available; insufficient stock does NOT block the line (service shouldn't be held up). Restore on `delete_line`.
- **Cost price owner-only**: service staff see selling price but not purchase cost (same pattern as stock purchase_price).
- **qty_on_hand CHECK >= 0**: prevents negative inventory at the DB level; deduction is skipped rather than rejected when insufficient.

## 2026-11-29: D13 Auto-match stock→tasks
- **One task per lead, not per match**: avoids task flood when a lead matches 5 items. Task links to the lead; lead detail already shows all matching stock.
- **Hooked into create, not update**: runs only on lead create and stock create. Editing HP/budget on an existing lead does not retrigger (keeps it simple; staff can manually check matches on the lead page).
- **Reuses D6 match rules**: same deterministic `match()` function. No LLM, no new migration (Task.type is String(30)).
- **Deduplication**: skips creating a `stock_match` task if one is already pending for that lead.

## 2026-11-29: D12 Quick Add HP/budget fields
- Frontend-only change: HP and budget inputs added to Quick Add form below model.
- API already accepted `hp_wanted` and `budget_max` on `POST /v1/leads` since D6.
- HP clamped 10–150 (inputMode numeric, 3-digit max). Budget is free numeric (stripped non-digits).
- Both optional; sent as null when empty or out of range.

## 2026-11-28: D11 Mitra suggests stock
- **Rule-based, not LLM**: reuses D6's deterministic `match()` (HP, budget, brand/model words) in the agent's `respond` node. The LLM never sees stock data, so it can't hallucinate prices or availability. Output guards don't need updating because the suggestion text is code-generated, not model-generated.
- **Appended to the reply, not a separate message**: one WhatsApp message = LLM reply + stock block. Avoids burning the 24 h window on a second send.
- **Max 3 suggestions** sorted by match score. Each line shows brand, model, year, HP, ₹ price. Multilingual header (en/hi/mr from `customers.language`).
- **No new tool call by the LLM**: `suggest_stock` is called deterministically in `respond`, not offered as an LLM-callable tool. Keeps the graph simple and the LLM out of inventory decisions.

## 2026-11-28: D10 job card on WhatsApp
- **Reuses the outbox + session/template pattern** from D6 stock share: within 24 h window → `wa_session` with a formatted text body, outside → `wa_template` (`job_card_summary_v1`, 4 vars: customer name, job number, tractor model, bill amount). Template requires `consent_whatsapp`; session messages don't. Opt-out always blocks (409 `opted_out`).
- **Idempotent per click** via `jobshare:{job_id}:{client_key}` (same outbox dedup as inbox replies and stock share). Different clicks create new outbox rows — deliberate, since the job may have changed between sends.
- **Cancelled jobs refuse** (409 `job_cancelled`); the button is hidden in the UI anyway.
- **Message body is multilingual** (en/hi/mr, chosen by `customers.language`), formatted with dealer name, job number, tractor model, complaint, work done, bill/paid/balance and next-service info. `fmt_inr` for ₹ grouping. Template vars are language-independent (names and numbers).
- **No migration**: uses existing outbox, conversations, customers, service_jobs tables.
- **Frontend**: `MessageCircle` button on job detail, generates a unique `client_key` per click, shows "Sent!" after success, disabled while sending or after sent.

## 2026-11-28: D9 settings hardening (revocation + audit)
- **Token version, not a denylist**: one integer per user, copied into staff tokens. Bumping it kills every outstanding access and refresh token at once; nothing to expire or clean up. Bumped on deactivate, role change and sign-out-everywhere (rename keeps sessions).
- **Checked on every staff request** with one PK lookup (active, token_version, role). Cost accepted for the pilot; cache in Redis only if it shows up. Farmer tokens are unaffected.
- **Audit log is append-only in the database**, not just in code: RLS has only SELECT and INSERT policies and the app role has no UPDATE / DELETE grant, so even a buggy route can't rewrite history.
- **Recorded in the same transaction as the change** (rolled-back change = no audit row), with only changed fields as [before, after]; money as exact strings.
- **What is audited**: who can do what (staff), money (prices, sale, discount, payments, write-offs), settings, and staff logins. Not every lead edit: those already have lead_events.

## 2026-11-28: D8 background jobs + needs attention
- **Lapsed reservations release automatically** at 00:20 IST (day after `reserved_until`); nothing is silently lost: the reserving customer's open lead gets a timeline note so sales can follow up.
- **Orphan photo sweep deletes only files with no DB row** after a 24 h grace (an upload may still be committing); a row whose file is missing is reported, never deleted, because the row is the record.
- **Both jobs are idempotent sweeps**, not per-item scheduled tasks: safe to re-run, survive worker restarts (same stance as lead routing SLA).
- **"Needs attention" is counts, not lists**, computed under the dealer's RLS context, shared by the dashboard and the brief. The brief line keeps only non-zero items in urgency order and stops at 60 characters (BSP variable limit).

## 2026-11-28: D7 job card line items
- **Lines own the bill once they exist**: delivery uses parts + labour + other minus discount; a typed final amount must match exactly (422 `final_amount_mismatch`), so the job card, the delivered amount and the due can never disagree. Jobs without lines keep the D2 typed-bill flow.
- **Not a GST invoice**: the printed card says so. GSTIN / HSN / tax lines need an accountant's spec and are out of scope.
- **Discount is a job-level amount**, never above the subtotal; no per-line discounts (keeps counter staff from guessing).
- **Lines freeze on delivery / cancel** (409 `job_closed`), same as other job edits.
- **Next service by hours**: the hour meter at delivery can only go up; the hours target must exceed it. The reminder still runs on a date, estimated at `service_avg_hours_per_day` (4) and clamped to 7-365 days, because nobody reads the meter between visits.
- **Parts suggestions come from the dealer's own past lines** (last price + use count, RLS-scoped). No shared parts catalogue yet.

## 2026-11-27: D6 used stock <-> leads
- **Matching is a rule, not a model**: HP from `leads.hp_wanted` or the first "<n> HP" in `model_interest`; > 10 HP apart or > budget + 10 % excludes; brand / model words add score. Explainable reasons ("HP fits", "In budget") show on every match. Only open leads and available stock.
- **Staff actions per pair live in `lead_stock_links`** (shared / interested / not interested); "not interested" drops the pair from list counts but stays visible. Marking interest never downgrades on a later share.
- **Share = one WhatsApp message with a link**, not image uploads: inside the 24 h window a session text; outside it the `used_stock_share_v1` template, only with `consent_whatsapp` (marketing-style message). Opt-out always blocks. Idempotent per client key, same as inbox replies.
- **Public listing via HMAC token per share link** (30 days, no login). It shows only buyer-relevant fields: never registration number, purchase price, buyer names or other leads. Sold items stay openable but show "already sold" without price. Opens are counted on the link and the first open writes a lead timeline note, so sales sees who looked.
- **Customer language** comes from `customers.language` into the link (`?l=`), rendered with its own i18n provider so the farmer's device setting isn't overwritten.

## 2026-11-26: D5 Mitra handoff inbox
- **Ownership stays on `leads.needs_human`** (the customer's latest open lead, the same rule Mitra's `load_context` uses). No new table or migration; take over = true, let Mitra reply = false.
- **A staff reply takes the chat over** automatically, so Mitra never talks over a human. Resuming closes the pending `agent_handoff` task as skipped; a reply closes it as done. Mitra answers again from the customer's next message, not retroactively.
- **Staff replies use the outbox** (`wa_session`), same as Mitra, so opt-out and the 24 h window are enforced in one place. The API also refuses up front (409 `opted_out` / `outside_session_window`) so staff get a clear message instead of a silent rejection.
- **Authorship from the idempotency key** the outbox copies onto messages: `agent:` = Mitra, `staff:<user_id>:<client_key>` = staff. The client key makes a retried send idempotent. Replies are not offline-queued: a reply delivered hours late (or after the window closes) is worse than a visible failure.
- **"Why this reply?" is the stored `agent_runs` row** (outcome, reason, intent, trace, model, tokens, latency) shown per inbound message, with reason codes mapped to plain en/hi/mr labels.
- **Owner + sales only**; service and recovery roles don't see chats.

## 2026-11-24: D4 used-tractor inventory
- **Photos never stored as uploaded.** Pillow decodes every file (non-images and decompression bombs rejected), applies EXIF orientation, then re-encodes JPEG without metadata (phone photos carry GPS), longest side 1600 px. Max 8 per item, 8 MB per upload.
- **Storage adapter** (`put/get/delete`), local disk under `MEDIA_DIR` for the pilot; keys are `{dealer_id}/{uuid}.jpg`, validated by regex + resolved-path check (no traversal). Swap to S3/R2 without touching callers.
- **Signed, expiring media URLs** (HMAC over key + expiry, 1 h) instead of bearer-auth image routes: `<img src>` cannot send headers, and the same URLs can later go to farmer-side browsing without exposing the bucket.
- **Purchase price is owner-only** in and out: hidden from sales in every response, dropped if sales sends it on create, 403 on edit. Margin shown to owners only.
- **Sale with balance -> due**, same pattern as service delivery: one due per stock item (partial unique index on `customer_dues.stock_id`), assigned to the least-loaded recovery user, due in 30 days by default.
- **Days in stock** counts from `acquired_on` (editable at create, never future); 90+ days is flagged on the list, summary and owner dashboard.

## 2026-11-24: D3 dealer settings
- **Never lock a dealer out:** at least one active owner at all times (role change and deactivation both checked); an owner can't deactivate themselves.
- **Deactivation hands work over** in the same transaction: open leads, pending tasks, open dues and active service jobs move to one chosen active user of the dealer (default: the acting owner). Nothing is orphaned on a person who can't sign in.
- **One staff login per phone** stays (global unique `users.phone`); invite reports `phone_taken` (409).
- **Owner-editable profile fields only:** brands, WhatsApp number, town, default customer language, business hours. Name, verification, status and routing cap stay with platform admins. Written through a platform session scoped to the caller's dealer (same pattern as brief settings) so `dealers` keeps admin-only RLS writes.
- **Business hours validated server-side** (known days, close after open, at least one open day) because they drive the Guide routing SLA.

## 2026-11-24: D2 service job cards + dues recovery
- **Money never moves through Agrodesk** (v1 trade-off 11). Dues are a ledger; staff record payments the customer made to the dealer (cash / UPI / cheque / bank + reference). No payment links, no customer debt messages from us.
- **Balance is stored, not summed on read**, and kept honest by DB CHECKs (`0 <= balance <= amount`, settled ⇒ balance 0, written_off ⇒ reason). Overpayment and future-dated payments are refused (422).
- **Reuse tasks for both workflows** (new `tasks.service_job_id`, `tasks.due_id`; at most one subject per task) so mechanics and recovery staff work from the same Today list. Allowed outcomes and the suggested next date depend on the task type; a closed task can't be marked again (409).
- **One pending follow-up per open due.** Created with the due (at its due date, 10:00 IST, never in the past), rescheduled by each outcome, moved with the due on reassignment, and skipped when the due settles or is written off. A dispute hands the next follow-up to the owner.
- **Default recovery assignee** = active `recovery` user with the fewest open dues; else the owner.
- **Delivery creates the bill due**: an unpaid balance at delivery becomes a `service_bill` due (due in 7 days), one per job (partial unique index).
- **Service reminders**: staff task 3 days before the next-service date; customer WhatsApp template only with `consent_whatsapp` and no opt-out. Each due job is marked processed whether or not it was sent, so no-consent customers aren't re-scanned daily.
- **Roles**: service jobs = owner + service; dues = owner + recovery; write-off = owner only. Leads nav is hidden from service/recovery staff. The owner's 5-slot mobile bar is unchanged; Service and Dues are reached from a dashboard card (and the desktop sidebar).
- **Job numbers** are per dealer (`max + 1` under a unique key, retried on conflict); fine at pilot volume.

## 2026-11-24: D1 owner dashboard + daily brief (design v1 §1.1, §3.5)
- **Owner only.** Dashboard, brief settings and preview require role `owner`; staff keep Today/Leads.
- **Live aggregates, no cache yet.** Pilot scale (≤5 dealers) makes a few indexed COUNTs cheap; the 5-min cache / read replica from design §3.6 waits until it hurts.
- **Definitions:** overdue = open lead with `next_action_at < now` (the planner's 2 h threshold is for alerts, not the owner view); "lost this month" comes from `stage_changed → lost` events, not `updated_at`; Guide response rate counts only resolved routes (responded / (responded + re-routed)), pending routes excluded; all day/month bounds are IST.
- **Brief = WhatsApp template**, because it is business-initiated outside any session window. One template body per language lives in code and drives both the BSP submission and the in-app preview so they cannot drift. Sent from Agrodesk's own number (`PLATFORM_WHATSAPP_NUMBER`), not the dealer's Mitra number.
- **Outbox reuse:** `outbox.customer_id` became nullable and `recipient_user_id` was added (check: exactly one). Staff messages are template-only and never create customer conversations/messages. Idempotency key `brief:{dealer}:{IST date}:{owner}`.
- **Schedule:** per-dealer `brief_time` (05:00–11:00 IST, 15-min steps) swept every 15 min; claimed once per dealer per IST day in `job_runs` (savepoint so a lost claim never aborts the tx); skipped if more than 3 h late.
- **RLS kept strict on `dealers`:** tenants still cannot write their own dealer row (so nobody self-verifies). `PUT /brief-settings` uses a platform session and touches only the two brief fields on the caller's dealer.

## 2026-11-24: Admin console
- **One PWA, role-routed.** Platform admins land on `/admin` (not the dealer Today page); the dealer and farmer areas bounce them there. Guard is client-side for UX; every admin API is still `require_role("platform_admin")`.
- **English-only** for now: internal ops tool, no farmer-facing strings.
- **Every destructive admin action takes a note** (remove post, resolve dispute, close flag, revoke badge) so the audit trail always says why. Unverify asks for confirmation since it stops lead routing.
- New list endpoints: `GET /v1/admin/dealers?verified=` (owner, service areas, 30-day routed count; unverified first) and `GET /v1/admin/rentals/bookings?state=disputed|resolved` (with history).

## 2026-11-22: F4 trust signals (design §3.7)
- **Badges, not numbers, in public.** Other farmers see badge chips only. Your own numbers (progress, rental rating) appear only on your profile.
- **trusted_renter:** ≥ 5 rentals completed by both sides (either role) in 365 d AND no open disputes. **helpful_neighbour** (new, not in design): ≥ 25 helpful marks on own published posts in 365 d from ≥ 10 distinct farmers. `trusted_seller` deferred (no private-sale flow), `verified_expert` comes with Expert Q&A.
- **Computed by code, stored with history.** `farmer_badges` rows carry awarded_by / revoked_by / reason / evidence (signals at award time). One live row per badge (partial unique index).
- **When recomputed:** nightly beat job (02:15 IST) for every farmer touched in the window; immediately for both parties on rental completion, dispute and resolve; on every self-view of `/v1/farmer/trust` so progress and badges never disagree.
- **Admin revoke sticks** for 90 days (system won't re-award). System revokes when a rule stops holding (e.g. open dispute).
- **Anti-gaming:** ratings and helpful marks from accounts < 7 d old at the time don't count (rental listing rating averages too). Pairs who rated each other on ≥ 3 bookings in 90 d become an open `trust_flags` row for admin review (one open flag per pair). No automatic penalty: an admin decides.
- **RLS:** live badges readable by any farmer; history + flags admin-only; writes admin/system only.

## 2026-11-22: F3 community feed + moderation (design §3.4, §3.8)
- **Typed posts:** ask, need_equipment, offer_equipment, price_report, scheme_alert, experience. `price_report` requires crop + price (paise) + unit. Expiry per kind: prices 3 d, equipment 14 d, scheme alerts 30 d, others none.
- **Ranking in Python** over ≤500 recent candidates (30-day window): `0.6·locality + 0.3·recency + 0.1·helpfulness`; locality village 1.0 / tehsil 0.7 / curated neighbour 0.4 / district 0.1; recency half-life 48 h; helpfulness capped at 20 marks. First page under 10 items widens to the whole district. No Redis cache yet (pilot volume); add per (tehsil, tab, page) 60 s when §6 trigger hits.
- **Helpful, not likes:** the count is hidden below 10. Counters (helpful, replies) are kept by SECURITY DEFINER triggers, so readers never write others' posts.
- **Moderation layer 1 (code, always on):** Indian mobile numbers in any script's digits (normalised via `unicodedata.digit`) and blocklisted words → rejected at submit with a fixable reason. Links, UPI handles, known scam phrases → `in_review` + queue. 5 posts/h, 30 replies/h per farmer. The abuse blocklist is loaded at deploy (`moderation.load_blocklist`), not kept in the repo.
- **Layer 2:** `ContentClassifier` protocol, `FakeClassifier` in dev. Confidence < 0.7 or provider error → queue, never auto-block (code layer is the floor).
- **Reports:** each report queues the item (one open queue row per target, reasons merged). 3 reporters since the last human decision → auto-hide (`in_review`). Admin approve/remove closes the item with decided_by/note/time (audit).
- **Writes in platform context** (they touch the admin-only queue); reads (feed/detail) in farmer RLS context: published or own.
- **Not yet:** voice posts (STT adapter), real LLM classifier, warn/suspend actions, appeals, rating-ring detection, moderation admin UI.

## 2026-11-22: F2 rental exchange (design §3.5)
- **Pull matching, not push.** Owners see open nearby needs for kinds they list (`/v1/rentals/needs/nearby`); renters browse nearby listings or a need's matches. The Celery + WhatsApp-template push in the design waits for the BSP; the per-owner daily cap applies then.
- **"Nearby" = the F0 tehsil map** (own, curated neighbours, same-district fallback), not a per-listing `service_area` JSON. A booking outside that set is refused (`too_far`).
- **No double booking, enforced in Postgres:** `EXCLUDE USING gist (listing_id =, daterange &&) WHERE state IN ('agreed','in_progress')` (btree_gist). The service checks first for a clean 409; the constraint is the backstop. Agreeing auto-declines overlapping pending requests.
- **Availability without leaking bookings:** `rental_listing_busy()` is SECURITY DEFINER and returns only a boolean, since bookings are party-only under RLS.
- **Masked contact in-app** (not a WA relay yet): the phone is revealed only after both parties tap "share", and only from agreed onwards.
- **Ratings trust gate twice:** service check + `BEFORE INSERT/UPDATE` trigger (`rental_ratings_gate`): completed_by_both|rated only, party → other party only, once per side. Both rated → `rated`.
- **Disputes:** either side, from in_progress or within 7 days of completion, with a reason; resolved only by platform admin.
- **RLS:** listings and open needs are readable by any farmer (the marketplace), writable by the owner only. Bookings/events are party-only. Ratings are readable by any farmer (public trust signal). Two-party writes run in platform context with explicit party checks.
- **Money in paise**, no payments in-app. Rentals legal disclaimers still open (design §1.3).
- **Not yet:** host verification for high-trust rentals (design §1.1), WhatsApp notifications, voice needs.

## 2026-11-22: F1 consented lead routing (design §3.3)
- **Re-route via sweep, not per-lead ETA tasks.** Celery beat runs `process_due_routes` every 5 min with `SELECT … FOR UPDATE SKIP LOCKED`. Survives worker restarts, idempotent, worst-case 5 min late.
- **SLA = 4 business hours** in the dealer's `business_hours` (`{"mon": ["09:00","19:00"], …, "sun": null}`, IST; default Mon–Sat 9–19). An all-closed or broken schedule falls back to the default so SLAs can't stall forever.
- **"Responded" = any staff action** on the routed lead: stage transition or a call/note/opt-out event. PATCH edits don't count.
- **Ranking:** nearest service tehsil (own, curated neighbour, same-district fallback) → home-tehsil match → 90-day response rate (new dealers start at 0.5 until 3 routes) → capacity left today (`routing_daily_cap`, default 20). Only `verified_at IS NOT NULL` + active dealers. Brand match is case-insensitive exact on `dealers.brands`; no brand = any.
- **Candidates fixed at creation** (top 4 = 1 + max 3 re-routes). Re-checked for verification at each hand-off. Exhausted → `waitlist`.
- **On re-route** the old dealer's lead goes `lost` (`rerouted_sla`) with a `re_routed` timeline event and tasks skipped. No WhatsApp notice to the dealer yet.
- **Consent:** server-held versioned texts (en/hi/mr reviewed-pending; other languages get English and the response says so). Client sends version + language; server stores its own text. Changing wording = new version. App flow requires consent_granted=true; recording a "NO" will come with the WhatsApp Guide.
- **Anti-abuse:** 3 interests / farmer / 24 h; one open interest per brand. Phone-reputation (Lookup-style) checks still TODO.
- **Cross-tenant writes run in platform context** with explicit ownership checks (same pattern as onboarding). Farmer sees the dealer via a snapshot on the interest (business name + public WhatsApp number), never by reading dealer tables.

## 2026-11-22: F0 farmer foundation (all-India)
- **Scope is all of India**, not the pilot tehsil. Location PKs = LGD codes; names in `names` JSONB keyed by language; loaded from LGD CSVs via `scripts/import_lgd.py`. No geography hard-coded in migrations.
- **Language fallback for place names:** exact language, else untagged local name if same script, else English. Importer auto-tags unambiguous scripts (Tamil→ta, Telugu→te, …); `--local-lang` only applies to names in that language's script, so a multi-state file can't mislabel.
- **UI chrome fallback is English, not Hindi**, for languages without a UI catalog yet (en/mr/hi exist). Farmer content languages: en hi mr gu pa bn as or ta te kn ml ur.
- **Accounts → profiles.** `accounts(phone)` is the identity; `users` (dealer staff/admin) and `farmers` are profiles. Tokens carry `kind` = staff | farmer | account. `get_current_user` is now staff-only, so every existing dealer route rejects farmer/onboarding tokens with 403 `staff_only`.
- **Unknown phones now get an account-only token** (was 401) that can only browse locations and call `POST /v1/farmer/onboard`. Login defaults to the staff profile when both exist; `POST /v1/auth/switch-profile` changes it.
- **Age gate:** self-declared DOB stored on the account, 18+ enforced at onboarding. Stronger verification still pending legal (design §3.1).
- **Farmer RLS:** new GUCs `app.current_farmer`, `app.current_account`; `farmers` and `accounts` rows visible only to self or platform admin.
- **Onboarding runs in platform context** (same as OTP verify) with explicit ownership checks, since the farmer row id doesn't exist yet when RLS would need it.

## 2026-11-22: System Design v2 — two-sided app
- See `docs/SYSTEM_DESIGN_v2.md`. Supersedes `docs/SYSTEM_DESIGN.md` on the new scope: dealer/farmer split, location hierarchy with tehsil neighbours, consented lead routing with SLA re-route, typed community feed, rental exchange state machine, subsidy rules engine, deterministic trust signals, two-layer moderation, expert Q&A queue, STT/TTS adapter pattern.
- 12 numbered trade-offs in §5. 7 assumptions in §7 that must be validated during the pilot.

---

# v1 Decisions (added 2026-12-17)


---

## D-2026-12-17-08 Sarvam + Pipecat for Marathi and Hindi voice
- **Status:** Accepted
- **Decision:** Sarvam provides speech-to-text and text-to-speech for Marathi and Hindi, running on Pipecat, for Kisan Mitra voice input/output and the calling bot. Sarvam sits behind the voice adapter interface in `packages/channels/voice`.
- **Why:** The team has already used Sarvam with Pipecat.

## D-2026-12-17-07 Agent and repo workflow
- **Status:** Proposed
- **Decision:** All coding agents follow `AGENTS.md`. Finished work is recorded by ticking `docs/ROADMAP.md`, adding one file in `docs/worklog/`, and updating `CHANGELOG.md`; `docs/PROGRESS.md` holds only Now, Next and Blockers.
- **Why:** The team uses different coding agents; each must get full context from the repo alone. One worklog file per task avoids merge conflicts between parallel agents.
- **Consequences:** PRs without a ROADMAP tick and worklog entry are not merged.

## D-2026-12-17-06 Farmer assistant is "Kisan Mitra"
- **Status:** Proposed (interpretation to confirm)
- **Decision:** One farmer-facing RAG and conversational assistant, Kisan Mitra, covers the tractor guide and subsidy guidance (replacing the separate Shivar and Yojana agents in the brief).
- **Consequences:** One prompt set, one eval suite, one chat UI on web, app and WhatsApp.

## D-2026-12-17-05 Lead agent renamed Riva
- **Status:** Accepted (2026-12-15)
- **Decision:** Mitra is renamed Riva. Dealer agents: Riva (leads), Munshi (owner), Dada (used stock).
- **Consequences:** Rename across code, prompts, templates and UI with a prompt version bump and eval run (AGT-03).

## D-2026-12-17-04 Mobile stack: React Native with Expo
- **Status:** Accepted
- **Decision:** The Android app is built with Expo (React Native, TypeScript), not .NET MAUI or native.
- **Why:** Team already uses React and TypeScript; code sharing with the web app; official Clerk Expo SDK with native Google sign-in; EAS Build and over-the-air updates.

## D-2026-12-17-03 Mobile app lives in this monorepo
- **Status:** Accepted
- **Decision:** `apps/mobile` in this repo, with shared TypeScript in `packages/shared` (generated API client, i18n strings, design tokens, validation). pnpm workspaces; CI path filters so mobile builds run only when mobile or shared code changes.
- **Why:** One API contract, one PR across API, web and app, less overhead for a team of four.

## D-2026-12-17-02 Authentication with Clerk
- **Status:** Accepted
- **Decision:** Clerk with Google, email and phone-number SMS OTP sign-in for web and Android replaces our own phone OTP. Phone OTP covers farmers without Gmail. After first sign-in the user chooses Farmer or Dealer once; the API stores the role in our DB and mirrors it to Clerk public metadata. `dealer_id` and role are always read from our DB. Invited dealer staff skip the role choice.
- **Why:** Faster to build and safer than our own OTP stack; social sign-in; good SDKs for Next.js and Expo.
- **Open:** SMS delivery, price and DLT needs for Indian numbers through Clerk (AUTH-11); where Clerk stores user data, for DPDP notes.

## D-2026-12-17-01 v1 is an all-India product on web and Android
- **Status:** Accepted
- **Decision:** v1 serves dealers and farmers across India, not one district. Both workspaces ship on web and Android. The founder's Nashik dealership is one of 3 to 5 early-access launch dealers in different states; after four weeks, dealer sign-up opens across India.
- **Why:** The product is multi-tenant from day one; early access with a few dealers is a safety step, not a scope limit.
- **Consequences:** No hard-coded state, district, brand or language; all-India LGD data; tractor catalogue for all major brands; subsidy KB grows state by state; languages added in waves with review and evals.

## 2026-12-18: REPO-01 integration baseline

- The dealer branch retains Alembic revisions `0020`–`0023`. The stash's media label and conversation summary migrations become `0024` and `0025` after `0023`, preserving a single head. Subsidy migration `0011` remains under REPO-02.
- The fake providers remain the development defaults. Meta Cloud API supports configured business-number mappings and the existing single-sender setting. It requires the Meta app secret, and Gupshup inbound requests require its configured signing secret. Vendor selection stays in AGT-01, KM-01, and WA-01.
- The agent can notify staff on handoff and send a localized acknowledgement to customers with recorded WhatsApp consent. Attachment types appear in the inbox. Media download waits for an authenticated implementation.
- The partial Clerk implementation and overdue reminder are preserved in the stash for their roadmap tasks. The Clerk integration must verify Clerk sessions through JWKS and derive role and tenancy from the application database.


## 2026-12-18 — AGT-08 migration history and token accounting

- The sprint branch stacks on the draft REPO-01 integration. It keeps dealer revisions 0020–0025 and appends the farmer schema as 0026 and 0027, followed by AGT-08 as 0028. A database that previously ran the farmer branch’s 0020/0021 needs its schema checked and its revision mapped before an upgrade. The revision number alone cannot identify which schema it has.
- Riva checks its existing global and dealer switches first. It serializes budget decisions for each dealer and records actual provider-reported tokens in the same transaction as the run. One admitted run can take usage over the cap. Further runs are blocked once the cap is met. All graph and customer operations remain in dealer scope.
- Usage follows UTC calendar months, consistent with the existing usage service. The month marker makes rollover safe if the scheduled reset runs late or more than once.
- The merged Riva prompt is versioned as `riva-v2` because it retains REPO-01’s conversation summary. The fake-provider eval matched the REPO-01 baseline at 21/35 cases and passed all 21 cases tagged guard. Live-provider scoring is pending.


## 2026-12-18 — DWEB-06 dealer usage ledger

- Revision 0029 keys ledger entries by dealer, UTC calendar month, and metric. A new month carries forward that metric’s configured soft and hard limits. A missing limit is unlimited, with the existing Riva dealer budget and WhatsApp plan cap still applied.
- The ledger measures provider-reported Riva tokens, successfully sent WhatsApp messages, and UTF-8 bytes of persisted knowledge-base chunk text. KB uploads check their size before embedding, and deletion releases storage. The first row of a month initializes from existing dealer usage.
- Each action holds only its own quota row lock. WhatsApp processing also locks the outbox row and commits each delivery independently. Riva admits a run at its current balance and accounts for the actual provider tokens once the run finishes.
- The existing usage endpoint retains its period, counters, and feature fields and adds ledger metrics. The dashboard includes those metrics directly so warnings use its existing API request.


## 2026-12-18 — KM-05 farmer web chat

- The web chat uses browser speech recognition where available and always supports typed messages. Transcript review happens before sending. The API accepts short conversational history and an optional audio URL in its response.
- Catalogue replies use public catalogue data. The scheme path checks current dates and the signed-in farmer’s LGD state, and gives official sources without asserting eligibility. General retrieval takes shared knowledge only and uses the versioned `kisan-mitra-v1` prompt and response guards.
- The web request and response types are generated from the FastAPI operation. Run `python -m scripts.generate_farmer_chat_types` with `apps/api` on PYTHONPATH after a contract change.
- Run `python -m scripts.seed_subsidy_schemes` with `apps/api` on PYTHONPATH after importing LGD to load the shipped schemes. Android and Sarvam remain part of the roadmap task.


## 2026-12-18 — KM-06 private buying intent and consent

- Detect explicit buying intent, a supported timeline, and an unambiguous public catalogue model before creating a draft under the farmer’s RLS context. A draft contains structured model and timeline fields and does not transfer chat text, contact data, or dealer candidates.
- A separate idempotent consent action validates the caller’s ownership and the consent text version. It records the presented text and then uses the existing verified-dealer location and brand ranking. Kisan Mitra leads use `kisan_mitra` and follow the existing routed-lead SLA.
- A request with no match stays on the existing waitlist. Revision 0030’s downgrade explicitly stops if unconsented interests exist because the earlier schema cannot represent them.


## 2026-12-18 — DWEB-01 dealer appearance

The dealer shell owns a dark-default appearance backed by semantic CSS variables. The browser stores the dealer appearance choice. The public and farmer surfaces use the base palette, and workshop print output uses the light palette.


## 2026-12-19 — DWEB-04 signed photo uploads

- Deployed environments use a private S3 bucket. An actor- and tenant-bound ticket authorizes a five-minute PUT to a staging key with the expected length and a create-only condition. The API reads the staged object, removes EXIF and other metadata through the existing image pipeline, then publishes a separate JPEG key.
- Inbox jobs retain the storage key and create a fresh signed URL at dispatch and when reading the thread. The existing sweep retains referenced photos and removes expired staging files. Local development retains its multipart path.
- Apply revision 0031 before enabling inbox photos. The downgrade stops if image outbox records exist because the old constraint cannot represent them.
- For rollout, configure `MEDIA_STORAGE=s3`, `S3_BUCKET`, `S3_REGION`, and `S3_PREFIX`. Allow the web origin to PUT with `Content-Type` and `If-None-Match` in [S3 bucket CORS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ManageCorsUsing.html). Copy any existing sanitized JPEGs into the same relative keys under the configured prefix and verify reads and browser uploads on staging before switching storage.


## 2026-12-19 — DWEB-07 dealer and farmer screen states

Shared skeletons and retry controls cover workspace route boundaries and client data requests. Empty states describe successful empty results. Existing form-action messages remain in place, and the global offline indicator announces connectivity changes while preserving the offline queue.


## 2026-12-19 — DWEB-02 dealer mobile controls

Enforce 48×48 CSS-pixel targets at mobile widths in the dealer shell. Native checkbox and radio labels provide the hit area. Scrolling stays within wide tables and tall sheets. Links styled as buttons retain a single interactive element.


## 2026-12-19 — AGT-05 Munshi owner reports

- Munshi uses a LangGraph with fixed reporting tools. The owner session supplies the dealer ID. Each data query is explicitly dealer-scoped and runs under the tenant’s row-level security context.
- Common questions are handled without a model call. The versioned `munshi-v1` prompt receives only allowlisted generic topic words for other questions. Model calls use the dealer’s agent-token ledger. Answers are composed from the selected report, so model-generated reply text never becomes an owner answer.
- `MUNSHI_ENABLED` controls the global switch. The dealer’s existing agent switch applies to both direct and model-assisted reporting.


## 2026-12-19 — AGT-06 Dada stock notices

Dada reuses the dealer’s existing stock match, listing link, and WhatsApp outbox. It requires a recorded WhatsApp consent flag and a model, brand, or HP match. A dealer-scoped transaction lock protects the rolling seven-day cap, including pending messages. The worker rechecks consent, stock availability, match status, and sent count before delivery. Outside the WhatsApp session window, the dealer must configure an approved `DADA_STOCK_TEMPLATE` before Dada queues a message.


## 2026-12-19 — VOICE-01 one voice stack: port the Pipecat prototype, retire the separate agent

- **Status:** Proposed. The in-repo direction is decided; retiring the external agrodesk.xyz agent needs founder sign-off.
- **Context:** `claude/pipecat-installation-review-40ee9a` (also `claude/agitated-sinoussi-febc08`) has four unmerged commits from 2026-12-15: a Pipecat 1.18 pipeline with Sarvam STT/TTS, Silero VAD, a Plivo WebSocket transport, four voice agents (Mitra, Kisan Mitra, customer support, money recovery), a `voice_call_logs` table with RLS, and a global kill switch. It has no tests, predates REPO-01 and the Mitra→Riva rename, and its migration number `0020` collides with `0020_link_revoke`.
- **Decision:** Keep one voice stack: Pipecat + Sarvam, with telephony behind the voice interface (D-2026-12-17-08). Use the prototype as the starting point for VOICE-04, not as a merge candidate. Retire the separate agrodesk.xyz agent as a production path; reuse its recordings only with recorded consent and only as eval material.
- **Why:** The prototype already matches the chosen Sarvam + Pipecat stack, keeps voice outside LangGraph, and has a working tenant-scoped DB helper, call logging and guardrail-oriented prompts. A second production voice stack would duplicate prompts, consent, cost controls and on-call ownership.
- **Review findings that block a straight merge:**
  - **Auth and tenancy:** the WebSocket takes `dealer_id`, caller phone, customer and farmer ids from query parameters, and neither the answer URL nor the socket verifies a Plivo signature. The RLS context is therefore built from caller-supplied data. Resolve the dealer from the called-number mapping and verify Plivo requests before setting tenant context.
  - **Guardrails:** price, discount, delivery and subsidy rules exist only in the prompt, while text agents have tested code guards. Voice output goes straight to TTS. Add code-level output checks and a real handoff action.
  - **Consent and legal:** `call_disclaimer_text` is configured but never spoken. There is no recording consent, DND/TRAI check, retention rule or transcript redaction (VOICE-02 and VOICE-05).
  - **Tests:** none. Cross-tenant isolation, kill switch, tool authorization and consent have no coverage.
  - **Architecture:** vendor code lives in `apps/api/app/voice`, not behind `packages/channels/voice`, so there is no interface or fake for tests and vendor swaps.
  - **Cost and limits:** the pipeline bypasses `packages/llm`, the AGT-08 token ledger and usage limits; the call log's token and cost columns are never populated.
  - **Scope and naming:** the four agents predate the current product agents (Riva, Munshi, Dada, Kisan Mitra); money recovery and customer support are not in the v1 roadmap.
  - **Broken call setup:** `POST /voice/plivo/answer` emits `wss://{host}/voice/plivo/ws` with the placeholder never substituted, and forwards only `agent_type`, `language` and `dealer_name`. The WebSocket's `dealer_id`, `caller_phone`, `customer_id` and `farmer_id` therefore arrive empty on a real call, so the pipeline cannot resolve a tenant or log the call.
- **Operations:** pin and verify `pipecat-ai[sarvam,silero,websocket]` and `plivo` on Python 3.12. The kill switch returns spoken XML plus `<Hangup/>` from the answer URL (not an HTTP 503); the WebSocket path has no kill-switch check of its own.
- **Consequences:** VOICE-04 ports only the parts that fit the current scope: rebase, renumber the migration to `0032`, move Sarvam behind `packages/channels/voice`, verify Plivo requests, add guardrails and tests, and wire the call outcome to the lead transcript. VOICE-03 still needs a formal telephony vendor decision; Plivo is a candidate. The external agent's prompts and data are not merged.

## 2026-12-19 — REPO-07 CI pipeline

- GitHub Actions starts `pgvector/pgvector:pg16` and Redis as service containers, then runs the repository's own `infra/postgres/initdb/10-app-role.sh` so tests execute as the non-superuser `agrodesk_app` role. Makefile database URLs take `DB_HOST` and `DB_PORT` (default `localhost:5433`) so CI can point at the service on `5432` without changing rules.
- `make typecheck` is a ratchet: it checks the modules that are clean today (`app/models`, `app/schemas`, `app/data`) plus the web app via `tsc --noEmit`. Widening it to the remaining legacy mypy errors is REPO-09 rather than a CI waiver.
- The full pytest suite runs on every PR, followed by an explicit cross-tenant isolation step. Eval gating is the offline `scripts.eval_mitra --fake --min-pass-rate 0` smoke plus the eval harness tests; a live-provider eval threshold waits for AGT-01/AGT-02 (REPO-11).
- Seed prose in `app/data/subsidy_schemes.py` is exempt from ruff's E501 rule because wrapping scheme descriptions and official URLs hurts review diffs.

## 2026-12-20 - AGT-02 LLM fallback after exhausted retries

- **Decision:** `FallbackLLMProvider` wraps the configured primary and a secondary provider (`LLM_FALLBACK_ENABLED`, `LLM_FALLBACK_PROVIDER`, `LLM_FALLBACK_BASE_URL`, `LLM_FALLBACK_API_KEY`, `LLM_FALLBACK_MODEL_CHEAP`/`STRONG`). The fallback runs only when the primary fails with a transient error: timeout, network error, 429/5xx, or `llm_retries_exhausted`. Prompt and configuration errors (400/401/403/404, invalid JSON) propagate unchanged.
- **Why:** An unhealthy vendor should not take Riva offline, but a wrong key, retired model id or malformed prompt must surface immediately instead of being masked by a second vendor.
- **Interfaces:** `LLMResult.provider` identifies the adapter that answered (`anthropic`, `openai_compatible`, or `primary->fallback`). `AnthropicLLMProvider` now shares the OpenAI-compatible contract: timeout, bounded retries, `LLM_PRICING`, stable `LLMError` codes, per-call httpx client.

## 2026-12-20 - AGT-07 Langfuse tracing behind a Tracer interface

- **Decision:** Agent tracing goes through a `Tracer` protocol (`packages/observability`). With `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` set (and `TRACING_ENABLED=true`), `LangfuseTracer` posts one `trace-create` ingestion event per agent run; otherwise `NoOpTracer` is used. Traces include `prompt_version`, model, outcome, reason, intent, token/cost/latency and the step trace.
- **Privacy:** `userId` is `dealer:<uuid>`; `sessionId` is a truncated SHA-256 of the customer UUID. Message bodies, replies, names and phone numbers are never sent. Tracing errors are logged and never fail the run.
- **Status:** Staging/production verification is pending deployment credentials; code and mocked-HTTP tests are complete.

## 2026-12-20 - AGT-04 golden eval set expanded to 113 cases

- **Decision:** Keep the original 35 curated cases in `docs/eval/mitra_conversations.cases.json` and add `docs/eval/mitra_extended.cases.json` (78 cases). Total 113 cases: en 49, hi 34, mr 30, 11 code-mixed; six states tagged `state:*`; 53 deterministic guardrail cases (input guards + opt-out) that must pass 100% without an LLM call.
- **Why:** The eval harness is the gate for prompt/model changes. A larger multilingual, multi-state set catches regressions in indirect escalation classification and Devanagari grounding while keeping the guardrail bar deterministic for CI.

## 2026-12-20 - AGT-09 customer support cases and handoff backend

- **Decision:** Support requests are stored in dealer-scoped `support_cases` and append-only `support_case_events` (`0032_support_cases`, RLS tenant + platform-admin policies). Farmer endpoints use the platform session plus explicit ownership checks: the signed-in account's phone is matched to its own `customers` rows, and `dealer_id` comes only from the resolved customer row. Dealer inbox endpoints use the tenant session and roles `owner, sales, service`.
- **Triage:** Deterministic keyword rules in en/hi/mr (explicit category wins); acknowledgements are fixed templates with the case number and never mention price, discount, delivery, subsidy or a resolution time. No LLM call, so triage is reproducible and testable without a provider.
- **Idempotency:** Case creation is keyed by `(dealer_id, farmer:<customer_id>:<client_key>)`; staff replies by `(case_id, staff:<user_id>:<client_key>)`. Parts results expose availability only (never prices), and service job status omits estimate/final amounts.

## 2026-12-20 - AGT-10 support web chat and dealer inbox UI

- **Decision:** Farmer support lives at `/farm/support` with a bottom-nav item and home-screen bar; dealer support lives at `/support` and `/support/[caseId]` for roles `owner, sales, service`. The support inbox is a sidebar item (`secondary: true`) so the 6-item mobile bottom bar still fits 360 px; mobile staff reach it from the Today and Inbox headers.
- **UI:** All text comes from `support.*`, `nav.support` and `farmNav.support` in the en/hi/mr catalogs. The UI mirrors `apps/api/app/schemas/support.py` in `apps/web/src/lib/support.ts`; support screens never render prices or job amounts.

## 2026-12-20 - AGT-01 LLM provider and model tiers

- **Decision:** Use Anthropic Claude via the Messages API (`LLM_PROVIDER=anthropic`, `anthropic-version: 2023-06-01`). `claude-haiku-5-5` is the cheap tier for routine / high-KB-confidence turns; `claude-sonnet-5-5` is the strong tier for weak retrieval and harder reasoning. Defaults live in `app/core/config.py`; keys come from `ANTHROPIC_API_KEY` or `LLM_API_KEY`.
- **Benchmark (live, 113-case eval, both tiers pinned to each model, `docs/eval/bench-live.json`):** Haiku 103/113 (91.2%), guard 100%, en 45/49, hi 33/34 (97.1%), mr 25/30 (83.3%), ~$0.104 total, avg 2.16 s. Sonnet 105/113 (92.9%), guard 100%, en 45/49, hi 33/34 (97.1%), mr 27/30 (90.0%), ~$0.250 total, avg 2.37 s.
- **Why:** Both models pass 100% of deterministic guardrails and score strongly in Hindi; Sonnet costs ~2.4× Haiku for +2 cases, so routing routine turns to Haiku and weak-retrieval turns to Sonnet keeps spend near Haiku while giving hard cases Sonnet. Marathi is the weaker language and stays covered by the eval set.
- **Adapter fix:** live probing showed the Messages API requires `anthropic-version: 2023-06-01`; `packages/llm/anthropic.py` was sending `2024-10-22` and now sends `2023-06-01`.
- **Harness:** `scripts/bench_llm.py` is the repeatable benchmark (`--provider anthropic --models ... --json docs/eval/bench-live.json`).


## 2026-12-18 - FARM-04: farmer tractor catalogue

- **Decision:** Farmer tractor catalogue shares model data under the existing farmer session. Its response exposes brand, model, horsepower and supported drivetrain. Dealer prices and offers stay on the dealer catalogue path.
- Stored catalogue models override seed entries with the same brand and model, case-insensitively. The catalogue and Kisan Mitra reuse this shared source.
- Use existing public dealer stock and consented buying-interest pages for the farm.in

## 2026-12-27 — DWEB-10 web design target

- [DESIGN.md](../DESIGN.md) is the shared web design handoff. Its previews illustrate the approved direction. Track implementation separately in ROADMAP.
- The target appearance starts in System mode with persistent Light and Dark choices for both roles. This updates the earlier dealer dark default for the planned shared shell.
- The farmer home combines a compact Kisan Mitra banner with shortcuts. The dealer home emphasizes sales, collections, current balances and actionable tasks, with detailed AI profiles on a dedicated page. New tractors are tracked by unit. Server-side role, tenancy and brand checks must precede rollout.

## 2026-12-27 — DWEB-11 web foundation

- Use Tailwind 4 with its PostCSS plugin and load the previous theme aliases through @config. BoardUI components, semantic theme, emerald accent and typography live inside apps/web/src so standalone web builds have all required inputs. Existing cn callers use the BoardUI-aware merge function.
- Use React Aria Components for locale direction and Remix Icon for new controls. The shared next-themes provider follows System by default. Keep the existing agrodesk.dealerTheme storage key so a previous Light or Dark preference survives migration.
- The root layout permits zoom. The shared sheet scrolls its body under a fixed header with BoardUI ScrollFade. Existing screen callers keep their public component interfaces.

## 2026-12-28 DWEB-13 public pages

- Use Higgsfield for generated visuals. Serve optimized local WebP files. Use CSS scroll animations with a static fallback and respect reduced motion.
- Keep guided demos local to the browser and use the AGT-15 display names. No customer data or agent calls are needed. Role links indicate intent only. Existing authenticated routing controls workspace access.

## 2026-12-28 DWEB-14 UI sources

- Launch Codex at the repo root. The project shadcn server targets apps/web, where components.json defines @react-bits and @kobra. Keep KOBRA_TOKEN private and local. The other source connections live in .codex/config.toml.
- Keep BoardUI first. Check individual registry components for compatibility and licensing before adoption. Tool configuration adds no runtime UI dependency.

## 2026-12-28 AUTH-07 and ONB-01 to ONB-03 web registration

- Keep the existing development OTP service until Clerk is available. Reuse server profiles for returning accounts. Confirm new accounts after verification and persist the choice by creating a profile. Preserve the legacy staff-to-farmer switch pending a migration plan.
- Resolve owner identity using the verified account. The legacy owner_phone field is ignored. Store hours as daily opening and closing pairs and use the first service tehsil for the initial district unless already specified.
- New owner and staged staff records stay inactive pending approval. The owner can resume setup using their verified account and register sales, service and recovery staff during review. No invitation message is sent. Approval activates only the owner and staged records for this dealership. Business review does not grant independent brand verification.

## 2026-12-28 DWEB-15 dashboard data and actions

- Use original inline vector illustrations for the four available farmer routes. Reuse localized assistant identities and portraits from the public pages. The owner AI team section shows workload by responsibility. Counts represent dealership records, including staff tasks completed today, without attributing those actions to an assistant.

- Offer the catalogue, dealer stock, rentals and community until farmer selling and nearby results have working destinations. Talk opens the chat microphone instructions. Only an explicit microphone press starts dictation.
- Show used stock sales from the stock summary and ledger collections and outstanding dues from the dues summary. Keep the source scopes visible and show unavailable values on failure. Consolidated tractor-only metrics and filters require DWEB-17.

## 2026-12-28 REPO-05 isolated demo logins

- Only the dedicated demo launcher overrides OTP generation. It requires local mode, fake SMS, enforced row security, and the loopback agrodesk_local_web database. It binds to 127.0.0.1, accepts two synthetic numbers and reads two distinct codes from the process environment.
- The normal API still generates random codes. Both paths require an OTP request, hashing, expiry, attempt limits, profile resolution and normal token issuance. No demo codes are sent by SMS or stored in the repository.

## 2026-12-29 — REPO-15 Alembic revision 0032

- Keep support cases at revision `0032` and move farmer appeals to `0033`.
- At `0033`, inspect the live database to resolve which migration an existing
  `0032` database actually ran. Install the absent schema using the original
  DDL, preserve existing tables, and reject a partial support schema.
- Use the online upgrade for databases affected by the duplicate revision.
  The downgrade to `0032` returns to the canonical support-only schema and drops
  farmer appeals data.
