# PROGRESS

## Status (2026-11-21)
- Epic E0 scaffold created: monorepo layout, docker-compose (Postgres 16 + pgvector, Redis), Makefile, CI, API health endpoint + test.
- Verified (Python 3.13, cloud workspace): ruff lint + format clean, pytest 1 passed.
- Not verified: `make up` (Docker not available in the Cowork VM; run on your Windows machine with Docker Desktop).

## Done
- D1 owner dashboard + daily brief: migration 0012 (dealers.brief_enabled/brief_time; outbox can target a staff user via `recipient_user_id`, exactly-one-recipient check), dashboard_service (totals, open pipeline, sources this month, oldest overdue, Agrodesk Guide SLA + 30-day response rate, per-staff open/overdue/done-today; IST day/month bounds, explicit dealer_id filters), brief_service (WhatsApp template `owner_daily_brief_v1` in en/hi/mr, 15-min beat sweep, once per dealer per IST day via job_runs, skipped if >3 h late). APIs `GET /v1/dealer/dashboard`, `GET|PUT /v1/dealer/brief-settings`, `GET /v1/dealer/brief/preview` (owner only). PWA: `/dashboard` (owner-only nav entry) with tiles, Guide card, overdue list, pipeline bars, team table, brief on/off + time + preview. 140 backend tests pass (+8 new; 4 pre-existing test_kb failures); web typecheck + build clean; checked in browser (Marathi, desktop + mobile, preview + time change saved).
- F4 trust signals: migration 0010 (farmer_badges with history + partial unique live index, trust_flags), trust_service (signals, rules, recompute, rating-ring detection, admin revoke), nightly beat job, live recompute on rental completion/dispute/resolve and self-view, rating filter for new accounts on listing averages. APIs `/v1/farmer/trust`, `/v1/admin/trust/{flags,flags/{id}/close,farmers/{id}/badges/{badge}/revoke,recompute}`. PWA: badge chips on rental listings, bookings and post authors; "Your trust badges" with progress on farm profile. 132 backend tests pass; web build clean; badge + progress checked in browser.
- Infra fix: tenant isolation was silently off locally — the API/tests connected as `agrodesk` (superuser), and superusers bypass RLS even with FORCE. Now the app, workers and tests connect as `agrodesk_app` (NOSUPERUSER NOBYPASSRLS, created by `infra/postgres/initdb/10-app-role.sh`); alembic alone uses the owner via `MIGRATIONS_DATABASE_URL`. API refuses to start on an RLS-bypassing role (`ALLOW_RLS_BYPASS_ROLE=true` opt-out, ENV=local only). Earlier "N/N green" counts were only valid under a non-superuser. Verified as app role: 70 passed, 4 failed (pre-existing `test_kb.py` float*Decimal TypeErrors).
- F3 community feed: migration 0009 (posts, post_replies, post_helpful, content_reports, moderation_queue; counter triggers), two-layer moderation (`services/moderation.py`: script-agnostic phone block, link/UPI/scam flags, loadable blocklist, classifier protocol + Fake), locality-first ranking with district widening, reports with auto-hide at 3, admin queue + decide. PWA: Community tab (6 tabs, post cards with price display, helpful, report sheet), compose with price fields and blocked/in-review messaging, post detail with replies. 120 backend tests pass; web typecheck clean; post/blocked-phone/price/reply flow checked in browser.
- F2 rental exchange: migration 0008 (equipment_listings, rental_needs, rental_bookings with exclusion constraint, rental_booking_events, rental_ratings + trigger gate, rental_listing_busy fn), rental_service (nearby browse, needs, state machine, masked contact, ratings, admin resolve), `/v1/rentals/*` + `/v1/admin/rentals/bookings/{id}/resolve`. PWA: Rent tab (browse + request, post a need), My equipment (listings + nearby needs), booking page (actions, share contact, rate, history). 97 backend tests pass; web typecheck clean; owner/renter flow checked in browser through contact unmasking.
- F1 consented lead routing: migration 0007 (dealer verification + daily cap, farmer_consents, buying_interests, lead_routes, `agrodesk_guide` source, routed/re_routed/farmer_cancelled events), routing_service (ranking, business-hours SLA, sweep re-route, cancel), Celery beat every 5 min, APIs `/v1/farmer/interests*`, `/v1/dealer/service-areas`, `/v1/admin/dealers/{id}/verify|unverify`. PWA: `/farm/buy` with consent text, requests on farm home (call/WhatsApp/cancel), dealer lead list "Agrodesk Guide · Respond by". 88 backend tests pass; web typecheck clean; full flow checked in browser (Marathi farmer → Niphad dealer).
- F0 farmer foundation (all-India): migration 0006 (states/districts/tehsils/villages keyed by LGD code, tehsil_neighbours, dealer_service_areas, accounts, farmers + RLS), LGD CSV importer `scripts/import_lgd.py`, account→profiles auth (staff | farmer | account tokens, switch-profile, profiles list), `/v1/farmer/onboard|me`, `/v1/locations/*` incl. nearby with same-district fallback, admin neighbour edit. PWA: `/onboarding` (13 languages, state→district→tehsil→village picker), `/farm` home + profile, profile switcher on both sides. 75 backend tests pass (run as a non-superuser role); web typecheck + build clean; flow checked in browser (Tamil farmer onboarding).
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
- Owner brief: submit `owner_daily_brief_v1` (en/hi/mr bodies in `brief_service.TEMPLATES`) to the BSP; set `PLATFORM_WHATSAPP_NUMBER`; native-speaker pass on the hi/mr template + `dashboard` UI strings. `relative()` times ("2 days ago") are English-only across the app.
- Migration numbering: this branch's `0012_owner_brief` revises `0010`; the farmer branch has `0011_subsidy`. Whichever merges second re-points `down_revision` so there is one head.
- Pre-existing: 4 `tests/test_kb.py` tests fail with `TypeError: float * decimal.Decimal` in KB search on this machine. Unrelated to F0; needs a look.
- Load real LGD data: download state/district/sub-district CSVs (all India) and village CSVs per state from lgdirectory.gov.in, run `scripts/import_lgd.py` top-down. Verify the header aliases against the current export format on the first run.
- Curate `tehsil_neighbours` for the pilot district first (CSV `tehsil_code,neighbour_code,rank`); every other tehsil uses the same-district fallback until curated.
- UI catalogs exist only for en/mr/hi; other farmer languages get English chrome with native place names. Add catalogs (gu, pa, bn, ta, te, kn, ml, or, as, ur) with native-speaker review.
- New mr/hi strings (onboarding, farm, profiles, location) are machine-authored — include in the native-speaker pass.
- Dealer service areas: API done (`PUT /v1/dealer/service-areas`, owner only); no dealer UI yet. Admin verify has no UI either.
- Lead routing gaps: no WhatsApp notice to farmer on assignment / to dealer on re-route; dealer win/loss doesn't close the farmer's interest (dealer context can't write farmer rows: needs a system hook); declined consent not recorded from the app; phone-reputation anti-abuse not done.
- Consent texts (en/hi/mr) need legal + native-speaker review before pilot.
- Trust gaps: admin UI for flags/revokes (API only), trusted_seller once private sales exist, verified_expert with Expert Q&A, response_rate_30d signal once WhatsApp is live.
- Community gaps: voice posts + STT adapter, real LLM classifier (pick provider; benchmark Marathi/Hindi), admin moderation UI (API only), warn/suspend/appeal, Redis feed cache, deploy-time abuse blocklist per language (native speakers).
- Rentals gaps: WhatsApp push to nearby owners on a new need (cap 1/owner/day), WA relay instead of in-app contact, rental-host verification, voice needs, legal disclaimer copy, admin UI for disputes.
- Run `make up` locally with Docker Desktop to finish E0 "done when".
- Put `AGRODESK_PROJECT.md` at repo root (copy from the Claude Project).
- Marathi / Hindi translations are machine-authored; book a native-speaker pass on src/messages/{mr,hi}.json before pilot.
- Run `npm run e2e:install && E2E_OWNER_FIXED_CODE=... npm run e2e` locally once a dev user is seeded, to verify the Playwright smoke test.
- Marathi + Hindi opt-out phrases are first-pass; book a native-speaker review before pilot (`packages/channels/whatsapp/../message_service.py OPT_OUT_DEVANAGARI`).
- Pick a BSP: Gupshup / Interakt / WATI / WhatsApp Cloud API. Start the business-account application on day 1 (open decision L.3-1).
- Pick an embedding provider (OpenAI / Voyage / Cohere / self-hosted) and benchmark Marathi + Hindi retrieval before Mitra goes live.
- At > ~10k chunks for a single dealer, migrate kb_chunks.embedding from JSONB to pgvector `vector(384)` and switch kb_service.search to SQL cosine (`<=>`).
- Start E8 (Mitra lead agent on WhatsApp): plan first.
- On your Windows machine: install Python 3.12+, `make up` (an existing DB volume also needs `make db-roles` once), `cd apps/api && pip install -e ".[dev]"`, `make migrate migrate-test` (owner role), `make test` (app role — never run tests as `agrodesk`), then `python -m scripts.bootstrap_admin "+91<your-phone>" "Prasad"` to create the first platform admin.

## Human tasks (start day 1, in parallel)
- [ ] Apply for WhatsApp BSP account and submit templates
- [ ] Start baseline measurement (docs/baseline-sheet.md)
- [ ] Book farmer and dealer interviews (docs/interview-guides.md)
- [ ] Start collecting consented call recordings / voice notes for evals

## Blockers
- Decision needed: fate of the existing agrodesk.xyz voice agent (retire / reuse for E13 / keep separate).
- Timeline target not set (brief says 16 weeks; team wants faster).
