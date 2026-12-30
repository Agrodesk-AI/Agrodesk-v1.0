# Agrodesk v1 roadmap and checklist

**Goal:** ship Agrodesk v1 across India: farmer and dealer workspaces on web and Android, Clerk sign-in, working agents (Riva, Neel, Kabir, Naira, Mira, Kisan Mitra), on AWS.
**Plan:** six two-week sprints from 21 Dec 2026, production about 29 Mar 2027, four weeks of early access with 3 to 5 launch dealers in different states, then open dealer sign-up across India.
**Full roadmap doc (with timeline, testing plan, deployment steps):** https://claude.ai/artifact/E1F5VbB3nKXiKsTGfYe6BH

## How to use this file

- Every task has an ID. Use it in your branch name, PR title and worklog file.
- Claim a task: add `(in progress: <name>)` at the end of its line.
- Finish a task: `- [x] ... — 2027-01-08 Arya / Claude Code (#42)`.
- New work: add an unticked line with the next free ID in that section.
- "Built" lines describe work done before this file existed (from Jira, 17 Dec 2026). Verify them against the code in Sprint 0 (`REPO-06`).

Sprint tags: `S0` 21 Dec–1 Jan · `S1` 4–15 Jan · `S2` 18–29 Jan · `S3` 1–12 Feb · `S4` 15–26 Feb · `S5` 1–12 Mar · `S6` 15–26 Mar · `EA` early access 29 Mar–23 Apr.

---

## REPO: Repo and foundation

Built: monorepo, Docker Compose, Makefile, CI, RLS with non-superuser test role, customers/leads/events/tasks API, pgvector KB, WhatsApp adapters, admin console, provider adapter interfaces.

- [ ] REPO-01 `S0` Review the `local-docs-edits` stash and merge `Dealer-end-Features` into `main` (in progress: Codex)
  - Draft integrates the reviewed stash source. Python type errors, web lint setup, staging validation, and human review remain before merge.
- [ ] ~~REPO-02 `S0` Commit subsidy migration 0011~~ — struck 2026-12-19 OpenCode: 0011 was deliberately skipped; 0012 points at 0010 and the subsidy tables ship in `0027_subsidy_schemes`. `0011_subsidy.py` exists only on the unmerged farmer-side branch.
- [x] REPO-03 `S0` Add AGENTS.md workflow files (this file, PROGRESS, DECISIONS, worklog, PR template) — 2026-12-19 OpenCode (#17)
- [ ] REPO-04 `S0` Verify `make up` on a clean Windows machine with Docker Desktop
- [x] REPO-05 `S0` Verify the Playwright smoke test with a seeded user — 2026-12-28 Codex (local branch repo-05-local-demo-logins)
  - Verified real farmer and dealer sign-in with separate synthetic profiles in e2e/demo-login.spec.ts.
  - `apps/web/e2e/quick-add.spec.ts` exists but skips unless `E2E_OWNER_FIXED_CODE` is supplied; no seed script yet.
- [x] REPO-06 `S0` Audit "Built" lines in this file against the code; fix anything wrong — 2026-12-19 OpenCode (#17)
- [x] REPO-07 `S0` CI runs lint, type-check, unit, integration, cross-tenant and evals on every PR — 2026-12-19 OpenCode (#15)
  - Follow-ups tracked separately: full-tree mypy (REPO-09), web ESLint config (REPO-10), live-provider eval gate (REPO-11).
- [ ] REPO-08 `S0` Set up pnpm workspaces for `apps/web`, `apps/mobile`, `packages/shared`
- [ ] REPO-09 `S1` Clear the remaining mypy errors in `app/routers`, `app/services`, `app/agent`, `app/core`, `app/jobs`, `packages/llm` and `scripts`, then widen `make typecheck` to the full tree
- [ ] REPO-10 `S1` Add an ESLint 9 flat config to `apps/web` and run `npm run lint` in CI
- [ ] REPO-11 `S2` Gate PRs on the live-provider agent eval once AGT-01 and AGT-02 wire the chosen LLM provider (CI runs only the offline `--fake` smoke today)
- [ ] REPO-12 `S0` Restore the missing `AGRODESK_PROJECT.md` master brief referenced by `AGENTS.md` (or remove the reference); decide the fate of the stale root `PROGRESS.md` (deletion needs approval)

- [x] REPO-14 Load the Tailwind animation plugin using an ES module import — 2026-12-20 Codex
- [x] REPO-15 Resolve duplicate Alembic revision 0032 for farmer appeals and support cases. Validate clean and existing installations. — 2026-12-29 Codex (#19)

## AUTH: Clerk authentication

Built: phone OTP, JWT sessions, roles, token revocation (to be replaced by Clerk for sign-in; roles and RLS stay in our DB).

- [ ] AUTH-01 `S0` Clerk dev and prod instances; Google, email and phone-number SMS OTP sign-in enabled
- [ ] AUTH-02 `S0` Own Google OAuth client for production, branding and domain verification started
- [ ] AUTH-03 `S1` FastAPI dependency verifies Clerk session JWT (JWKS, issuer, expiry, authorised parties)
- [ ] AUTH-04 `S1` Map Clerk `user_id` to `users`; `dealer_id` and role only from our DB
- [ ] AUTH-05 `S1` Role mirrored to Clerk public metadata by the API only
- [ ] AUTH-06 `S1` Clerk webhooks (created, updated, deleted) with signature check and idempotency; DPDP delete path
- [ ] AUTH-07 `S1` Next.js: Clerk middleware, sign-in and sign-up pages in the design system
  - 2026-12-28 Codex — Web login and signup use phone OTP. Clerk middleware, Google and email await AUTH-01 to 06.
- [ ] AUTH-08 `S1` Staff invites by email; invited staff skip role choice
- [ ] AUTH-09 `S1` Remove or flag off old OTP endpoints; migrate test users
- [ ] AUTH-10 `S1` Cross-tenant tests pass under Clerk auth for every endpoint
- [ ] AUTH-11 `S0` Phone OTP via Clerk: confirm SMS delivery and price to Indian numbers, whether DLT sender registration is needed; test on Jio, Airtel, Vi, BSNL

## ONB: Role selection and onboarding

Built: all-India locations model, farmer profiles (F0), dealer settings and staff (D3).

- [ ] ONB-01 `S1` "Farmer or Dealer?" screen after first sign-in, saved server-side, one role per account
  - 2026-12-28 Codex — Post-OTP role confirmation and saved profile routing work. Permanent role locking awaits the legacy multi-profile transition.
- [ ] ONB-02 `S1` Farmer onboarding: language, state → district → tehsil → village, farm size, crops, WhatsApp, consent
  - 2026-12-28 Codex — Age, name, language and LGD location are implemented. Farm size, crops and consent remain.
  - API `POST /v1/farmer/onboard` creates a farmer profile (name, language, tehsil, village, DOB); farm size, crops, WhatsApp consent and the web/app wizard are missing.
- [ ] ONB-03 `S1` Dealer onboarding: create dealership (brands, district, service area, hours) or join by invite
  - 2026-12-28 Codex — Owner setup, review status and staged employee registration are implemented. Invitation acceptance, Manager, document uploads and per-brand activation remain.
- [ ] ONB-04 `S1` Dealer verification queue in ops console; agents off until verified
  - Admin queue exists (`/v1/admin/dealers?verified=`, `admin/dealers` page, approve in `routers/routing.py`) and routing excludes unverified dealers (`routing_service.py`). Agents themselves do not check `dealer.verified_at`; add that gate.
- [ ] ONB-05 `S1` Resume onboarding after the app closes
- [ ] ONB-06 `S2` Guided first-day checklist for dealers
- [ ] ONB-07 `S1` Load real all-India LGD data; generate tehsil neighbours for routing
  - Model and import tooling exist (`routers/locations.py`: `/v1/admin/locations/import/{level}` and `/import/neighbours`, bidirectional edges in `location_import`); real all-India CSV data is not loaded.
- [ ] ONB-08 `S3` Native-speaker review of hi and mr onboarding and consent strings

## DWEB: Dealer web workspace

Built: PWA shell, Quick Add, leads, offline queue, import, Today's Tasks, planner, inbox with media and assignment, dashboard and brief, service jobs and job cards, parts, dues ledger, used stock, audit log.

- [x] DWEB-01 `S2` Apply dark-first design system to dealer screens — 2026-12-18 Codex
- [x] DWEB-02 `S3` 360 px pass, 48 px touch targets — 2026-12-19 Codex
- [ ] DWEB-03 `S3` Ad spend entry and ad spend per delivery
- [x] DWEB-04 `S2` Move media to S3 with signed URLs — 2026-12-19 Codex
- [ ] DWEB-05 `S3` Admin console: create dealer, load KB, templates, usage
  - Admin pages exist for dealer verification, disputes, moderation and trust; LGD import endpoints exist under `/v1/admin/locations/import`. Create dealer, KB load, templates and usage views are missing.
- [x] DWEB-06 `S2` Usage ledger with soft and hard limits per dealer — 2026-12-18 Codex
- [x] DWEB-07 `S3` Empty, loading, error and offline states on every screen — 2026-12-19 Codex
- [ ] DWEB-08 `S2` Implement authenticated inbound WhatsApp media downloads and signed inbox previews
- [x] DWEB-09 `S3` Review overdue dues reminder scheduling against the existing follow-up tasks — 2026-12-19 OpenCode (#17)
  - Reviewed: `dues_service.py` keeps one pending `dues_followup` task per open due, reschedules by outcome (`not_picked` +1d, `paid` +7d if a balance remains, `refused` +3d, `dispute` +1d, promise date) and moves the task on reassignment; covered by `tests/test_service_dues.py`. No code change needed.
- [x] DWEB-10 Shared [web design guide](../DESIGN.md) and farmer and dealer dashboard previews — 2026-12-27 Codex (local branch dweb-10-design-handoff)
- [x] DWEB-11 Verify Tailwind 4 and BoardUI compatibility, migrate shared web styles and test System, Light and Dark on existing screens. — 2026-12-27 Codex (local branch dweb-11-web-foundation)
- [ ] DWEB-12 Resolve the web lint and recovery type-check failures recorded in the DWEB-10 worklog.
  - DWEB-11 resolved the lint error. Local recovery files still require matching translation keys and shared types.
- [x] DWEB-13 Build the public homepage and role pages with localized guided demos, reduced motion and direct dashboard entry per DESIGN.md. — 2026-12-28 Codex (local branch dweb-13-public-pages)

- [ ] DWEB-14 Connect and verify UI registries and Codex MCP sources.
  - 2026-12-28 Codex verified React Bits, AffectUI and BeUI. Pending HorizonX sign-in, ArcUI URL and licensed Kobra agent-map installation.

- [ ] DWEB-15 Build responsive farmer and dealer dashboards per DESIGN.md. (in progress: Codex)
  - 2026-12-28 Codex implemented both responsive home screens, four illustrated farmer shortcuts and an owner AI team overview. DWEB-16 and DWEB-17 remain before the full dashboard design is complete.
- [ ] DWEB-16 Add farmer selling and location-ranked listings with wider search and location changes.
- [ ] DWEB-17 Connect consolidated tractor sales, receipts and open balances to period and All/New/Used filters with matching record views.
- [ ] DWEB-18 Apply the imported Stitch designs to the responsive web experience and verify phone, tablet and desktop layouts. (in progress: Codex)
  - Farmer rental discovery now follows the Stitch equipment layout. Verified listing reflow, search and the rental workflow. Other routes remain open.
  - Both dashboards, the farmer catalogue and the buying request page passed phone, tablet and desktop checks. See the [worklog](worklog/2026-12-29-DWEB-18-dashboard-layouts.md). Other Stitch routes still need rollout verification.

## AGT: Dealer agents (Riva, Neel, Kabir, Naira, Mira)

Built: Riva (formerly Mitra) LangGraph agent with guardrails, handoff, stock suggestions, staff ping, Munshi brief, stock-match tasks.

- [x] AGT-01 `S0` Choose LLM provider (cheap + strong model), tested on hi and mr (DECISIONS) — 2026-12-20 OpenCode (sprint/agt-support-recovery)
  - Anthropic Claude: `claude-haiku-5-5` cheap tier, `claude-sonnet-5-5` strong tier. Live benchmark on the 113-case eval (`docs/eval/bench-live.json`): Haiku 103/113 (hi 33/34, mr 25/30), Sonnet 105/113 (hi 33/34, mr 27/30), both 100% guardrail pass; fixed Anthropic `anthropic-version` header to `2023-06-01`.
- [x] AGT-02 `S1` Real `LLMProvider` with timeouts, retries, fallback — 2026-12-20 OpenCode (sprint/agt-support-recovery)
  - Providers (`packages/llm`: OpenAI, OpenAI-compatible, Anthropic, fake) share timeouts, retries and stable error codes; `FallbackLLMProvider` retries on the secondary provider after exhausted transient failures. `choose_model` routes weak retrieval to the strong model.
- [x] AGT-03 `S1` Rename Mitra → Riva in code, prompts, templates, UI (prompt version bump + eval) — 2026-12-18 Claude
- [x] AGT-04 `S2` Eval set ≥ 100 cases (en, hi, mr, code-mixed, several states); 100% guardrail pass — 2026-12-20 OpenCode (sprint/agt-support-recovery)
  - 113 cases across `docs/eval/mitra_conversations.cases.json` + `mitra_extended.cases.json`: en/hi/mr + 11 code-mixed, six states, 53 guardrail cases passing 53/53 deterministically.
- [x] AGT-05 `S3` Munshi answers owner questions ("what is overdue") — 2026-12-19 Codex
- [x] AGT-06 `S3` Dada pushes matching used stock to interested leads (consent, 3-message cap) — 2026-12-19 Codex
- [ ] AGT-07 `S2` Langfuse tracing in staging and prod with prompt version
  - Local Claude run verified on 2026-12-24 by Codex. Confirm trace delivery with prompt version in staging and production.
  - 2026-12-20 OpenCode: `Tracer` interface, no-op default and Langfuse ingestion adapter implemented (`packages/observability`); every Riva run sends a trace with `prompt_version`, model, outcome, tokens/cost, dealer id and hashed customer id, no message text. Config via `LANGFUSE_HOST`/`LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY`/`TRACING_ENABLED`. Tested against a mocked ingestion endpoint. Left: deploy to staging/prod and confirm traces arrive in Langfuse (blocked on AWS/Langfuse credentials).
- [x] AGT-08 `S2` Per-dealer token budget; global kill switch per agent — 2026-12-18 Codex
- [x] AGT-09 `S3` Customer support backend: triage, service status, parts enquiries, complaint/callback handoff — 2026-12-20 OpenCode (sprint/agt-support-recovery)
  - `0032_support_cases` (`support_cases`, `support_case_events`, dealer RLS), deterministic en/hi/mr triage + acknowledgement, farmer endpoints authorised via the signed-in account's phone (own dealers, cases, service jobs without amounts, parts availability without prices), dealer inbox endpoints (summary, views, take-over, assign, idempotent reply, status transitions).
- [x] AGT-10 `S3` Customer support web chat + dealer inbox handoff — 2026-12-20 OpenCode (sprint/agt-support-recovery)
  - Farmer `/farm/support` screen (new request with acknowledgement, case timeline and messages, own service job status, parts availability) and dealer `/support` inbox + `/support/[caseId]` review screen (take-over, assign, status transitions, idempotent reply), localised in en/hi/mr.
- [ ] AGT-11 `S3` Money recovery policy and safe scheduling on the existing dues ledger
- [ ] AGT-12 `S3` Dealer web review of recovery recommendations and outcomes
- [ ] AGT-13 `S5` Stage and sign off both new web agents (en/hi/mr, 360×800 and desktop)

## KM: Kisan Mitra (farmer RAG assistant)

Built: KB tables, shared catalogue, hybrid search, expired-offer filter, subsidy KB and rules engine.

- [ ] KM-01 `S0` Choose embedding provider; benchmark hi and mr retrieval
- [ ] KM-02 `S2` Embeddings JSONB → pgvector with HNSW index and dealer filter
  - pgvector `embedding vector(384)` and cosine search (`<=>` with 0.7 vector + 0.3 keyword hybrid) are already in `0005_knowledge.py` and `kb_service.py`; HNSW index and retrieval benchmark remain.
- [x] KM-03 `S2` Subsidy KB: central schemes + Maharashtra with sources and dates; template for adding states — 2026-12-18 Claude Opus
- [x] KM-04 `S2` Finish subsidy rules engine; "guidance, not approval" wording — 2026-12-18 Claude Opus
- [ ] KM-05 `S2` Chat UI (web + app) with mic: Sarvam STT in, optional Sarvam TTS out
  - Web chat and API verified — 2026-12-18 Codex. Android and Sarvam STT/TTS integration remain.
- [x] KM-06 `S2` Buying intent → consent → lead routed to matching dealer anywhere in India — 2026-12-18 Codex
- [ ] KM-07 `S3` WhatsApp notices on assignment and re-route; close interest on dealer win or loss
- [ ] KM-08 `S2` Retrieval tests: no foreign-dealer chunks, no expired offers; KM eval cases
- [x] KM-09 `S2` Tractor catalogue covers all major brands sold in India — 2026-12-18 Claude

## VOICE: Calling bot (dealer side)

Built: unmerged Pipecat + Plivo + Sarvam prototype on `claude/pipecat-installation-review-40ee9a` (four agents, call log with RLS, no tests); not on `main`. An older agrodesk.xyz agent exists outside this repo.

- [ ] VOICE-01 `S0` Decide reuse or retire agrodesk.xyz voice agent
  - Decision recorded 2026-12-19 OpenCode: keep one in-repo Pipecat stack and retire the separate agrodesk.xyz agent as a production path, pending founder sign-off. See DECISIONS.
- [ ] VOICE-02 `S0` Start legal review: TRAI/DND, recording consent
- [ ] VOICE-03 `S1` Choose telephony provider; Sarvam STT/TTS adapter behind the voice interface (decided, D-2026-12-17-08)
  - The prototype uses Plivo; treat it as a candidate, not a decision. Commercial terms, DLT and TRAI checks remain open.
- [ ] VOICE-04 `S4` Voice runtime on Pipecat (with Sarvam), separate from LangGraph
  - Port, do not merge as-is: rebase, renumber the prototype migration to 0032, move Sarvam behind `packages/channels/voice`, verify Plivo webhooks and resolve the dealer from the called number, add code-level guardrails and tests. Drop the prototype's customer-support and money-recovery agents until they are in scope.
- [ ] VOICE-05 `S4` AI disclosure + recording consent; human takeover; transcript on the lead
- [ ] VOICE-06 `EA` Pilot on 20–30 consenting leads; go/no-go

## FARM: Farmer features

Built: rentals (listings, needs, bookings, masked contact, ratings), community feed, trust badges, public used-stock browsing.

- [x] FARM-01 `S3` Rental host verification and legal disclaimer — 2026-12-18 Claude Opus
- [ ] FARM-02 `S4` WhatsApp push to nearby owners on a new rental need
  - The Gupshup sandbox test and the rental alert implementation are deferred.
- [x] FARM-03 `S3` Real LLM moderation classifier for community — 2026-12-18 Claude Opus
- [x] FARM-04 `S4` Warn, suspend and appeal flow — 2026-12-20 Codex
  - Warning and suspension landed 2026-12-18. Appeals persist privately and are reviewed in the ops console.
- [x] FARM-05 `S4` Admin UI for trust flags and revokes — 2026-12-18 Claude Opus (pre-existing)
- [x] FARM-06 `S2` Farmer home in the design system (greeting, tiles, Kisan Mitra bar) — 2026-12-18 Claude Opus
- [x] FARM-07 Show rental listing verification and terms at the point of listing or booking — 2026-12-20 Codex
- [x] FARM-08 Add searchable farmer catalogue and link to dealer used stock — 2026-12-20 Codex
- [x] FARM-09 Let owners edit rental rates and inclusions and show those details before booking — 2026-12-20 Codex
- [x] FARM-10 Let farmers view and cancel open rental needs — 2026-12-20 Codex
- [x] FARM-11 Keep community pagination scoped to the selected category — 2026-12-20 Codex

## WA: WhatsApp channel

Built: outbox, BSP adapter interface (Meta Cloud API and Gupshup adapters), signed webhook, 24-hour window.

- [ ] WA-01 `S0` Choose BSP and apply for business account
- [ ] WA-02 `S1` Submit templates in en, hi, mr
- [ ] WA-03 `S1` Native-speaker review of hi and mr opt-out phrases
- [ ] WA-04 `S0` Decide own number per dealer vs shared number (DECISIONS)
- [ ] WA-05 `S4` Dealer self-serve WhatsApp onboarding flow
  - API built (`routers/whatsapp_setup.py`: config, save-byowaba, disconnect, test message); dealer-facing web onboarding UI and approved templates remain.

## MOB: Android app (Expo)

Built: design doc only.

- [ ] MOB-01 `S0` Scaffold `apps/mobile` (Expo, TypeScript, Expo Router) using `packages/shared`
- [ ] MOB-02 `S1` Clerk Expo SDK with native Google sign-in (development build)
- [ ] MOB-03 `S1` Role selection and onboarding screens
- [ ] MOB-04 `S2` Farmer workspace: home, Kisan Mitra chat with voice, rentals, community, used stock, profile
- [ ] MOB-05 `S3` Dealer workspace: Today, leads, Quick Add, inbox, dashboard
- [ ] MOB-06 `S4` Dealer workspace: service, dues, stock
- [ ] MOB-07 `S4` Push notifications (Expo push / FCM)
- [ ] MOB-08 `S4` Offline queue for Quick Add and outcomes; SecureStore for tokens
- [ ] MOB-09 `S5` EAS Build + Submit, signed AAB, Play App Signing
- [ ] MOB-10 `S5` Play listing, privacy policy, Data safety, content rating, account deletion link
- [ ] MOB-11 `S5` Closed testing with launch-dealer staff and farmers from several states

## INFRA: AWS and operations

Built: Docker Compose for local only.

- [ ] INFRA-01 `S0` AWS accounts, budgets, CloudTrail, MFA
- [ ] INFRA-02 `S1` Terraform: VPC, ECS, RDS (pgvector), ElastiCache, S3, CloudFront, WAF, Secrets Manager
- [ ] INFRA-03 `S1` Staging live; GitHub Actions deploys main to staging via OIDC
- [ ] INFRA-04 `S1` Alembic migration as one-off ECS task; manual approval for prod
- [ ] INFRA-05 `S2` Sentry (web, API, app), CloudWatch alarms
- [ ] INFRA-06 `S5` Backups with PITR; restore drill done and timed
- [ ] INFRA-07 `S5` k6 load test at 5x expected launch traffic
- [ ] INFRA-08 `S5` Runbooks: deploy, rollback, incident, agent kill switch, secret rotation
- [ ] INFRA-09 `S6` Production deploy with approval

## SEC: Security (see docs/design for the full web and Android checklists)

- [ ] SEC-01 `S5` Web/API checklist: all P0 items closed
- [ ] SEC-02 `S5` Android checklist: all P0 items closed
- [ ] SEC-03 `S5` OWASP ZAP baseline on staging; MobSF scan of the AAB
- [ ] SEC-04 `S5` Prompt-injection and guardrail evals at 100%
- [ ] SEC-05 `S5` Privacy policy and terms (en, hi, mr); tested account deletion

## TEST: Testing

- [ ] TEST-01 `S1` Integration test setup: Postgres + Redis in Docker, fake BSP, fake LLM, Clerk test tokens
  - Postgres 16 + pgvector + Redis via Docker Compose, fake BSP/LLM/embeddings and cross-tenant tests exist; CI provisions the same services (PR #15). Clerk test tokens remain, blocked on AUTH-01..10.
- [ ] TEST-02 `S3` Playwright E2E: sign-up → role → onboarding → core flows, at 360x800 and desktop
  - Specs exist (`quick-add`, `dealer-mobile`, `screen-states`) but are env-gated; sign-up → role → onboarding awaits AUTH and ONB.
- [ ] TEST-03 `S4` Maestro E2E on emulator and one low-end real phone
- [ ] TEST-04 `S5` Lighthouse budget met (first load < 3 s on 4G, Today JS < ~200 KB)
- [ ] TEST-05 `S6` UAT with 3–5 launch dealers in different states and farmers; signed off

## LAUNCH: All-India launch readiness

- [ ] LAUNCH-01 `S4` Dealer self sign-up from any state with document checks and verification queue
  - Self-serve onboarding API and the admin verification queue exist; document checks and the public sign-up flow wait on AUTH and ONB-01..04.
- [ ] LAUNCH-02 `S3` Brands, districts, service areas configurable; routing works in every district with SLA re-route
  - Routing, service areas, brand matching and SLA re-route are implemented and tested; real all-India LGD data load remains (ONB-07).
- [ ] LAUNCH-03 `S0` Language plan: en, hi, mr at launch; next languages in waves with review and evals
- [ ] LAUNCH-04 `S5` Support runbook and in-app help for dealers we have never met
- [ ] LAUNCH-05 `S4` 3–5 launch dealers in different states signed up, baseline numbers collected
- [ ] LAUNCH-06 `S5` Staff training video and guided checklist under 30 minutes
- [ ] LAUNCH-07 `EA` Early-access report; open sign-up across India
- [ ] LAUNCH-08 `S0` Decide billing: free early access with limits, Razorpay before open sign-up
