# Agrodesk 1.0 — Build Progress & Change Log

> Updated: 2026-12-15 | Branch: `main` | HEAD: `dc18acf`

---

## Project Status: MVP Feature-Complete (Pre-Testing)

All three development phases done. No production deployment yet.

---

## Phase 1: Foundation (E0–E7)

| ID | Feature | Status | Key Files |
|----|---------|--------|-----------|
| E0 | Monorepo scaffold, Docker Compose, Makefile, CI | Done | `docker-compose.yml`, `Makefile`, `.env.example` |
| E1 | Auth (JWT+OTP), multi-tenancy, RLS, cross-tenant test | Done | `security/`, `deps/`, `models/base.py` |
| E2 | Customers, leads, events, tasks with state machine | Done | `models/customer.py`, `models/lead.py`, `models/task.py`, `routers/leads.py` |
| E3 | Next.js 15 PWA shell, auth, Today page, Quick Add, leads UI | Done | `apps/web/src/app/(app)/` |
| E3.1 | Offline write queue, i18n (en/mr/hi), Playwright smoke test | Done | `idb` package, `next-intl` config |
| E4 | CSV/XLSX bulk import with duplicate policies + error report | Done | `routers/imports.py`, `openpyxl` |
| E5 | Planner with Celery beat + outcome reschedules lead | Done | `jobs/`, Celery beat config |
| E6 | WhatsApp gateway — outbox, BSP adapter, signed webhook | Done | `routers/webhooks.py`, `models/outbox.py` |
| E7 | Knowledge base + shared catalogue with pgvector | Done | `models/kb_*.py`, `routers/kb.py`, `routers/catalogue.py` |

## Phase 2: Farmer Side (F0–F4)

| ID | Feature | Status | Key Files |
|----|---------|--------|-----------|
| F0 | Farmer foundation — all-India locations, accounts, onboarding | Done | `models/farmer.py`, `models/location.py`, `routers/farmer.py` |
| F1 | Consented farmer-to-dealer lead routing with SLA re-route | Done | `models/routing.py`, `routers/routing.py`, `models/consent.py` |
| F2 | Rental exchange: listings, needs, bookings, masked contact, ratings | Done | `models/rental.py`, `routers/rentals.py` |
| F3 | Community feed with locality ranking and two-layer moderation | Done | `models/community.py`, `routers/community.py` |
| F4 | Deterministic trust badges with anti-gaming checks | Done | `models/trust.py`, `routers/trust.py` |

**Infra fix:** RLS enforcement — app and tests run as `agrodesk_app` (NOSUPERUSER NOBYPASSRLS).

## Phase 3: Dealer Side (D1–D16)

| ID | Feature | Status | Key Files |
|----|---------|--------|-----------|
| D1 | Owner dashboard + daily WhatsApp brief | Done | `routers/dashboard.py`, `jobs/send_daily_briefs` |
| D2 | Service job cards + dues recovery | Done | `models/service.py`, `routers/service.py` |
| D3 | Dealer settings (team, business profile, service areas) | Done | `routers/dealers.py`, `routers/users.py` |
| D4 | Used tractor and implement inventory | Done | `models/stock.py`, `routers/stock.py` |
| D5 | Mitra handoff inbox for owner and sales staff | Done | `routers/inbox.py`, `models/conversation.py` |
| D6 | Used stock ↔ leads matching + WhatsApp share | Done | Stock-lead matching logic |
| D7 | Job card line items, discount, hour-based next service | Done | Service model updates |
| D8 | Nightly reservation expiry, orphan photo sweep, needs-attention | Done | `jobs/expire_reservations`, `jobs/sweep_orphan_media` |
| D9 | Instant staff token revocation + append-only audit log | Done | `models/audit.py`, `routers/audit.py` |
| D10 | Send job card summary to customer on WhatsApp | Done | WhatsApp outbox integration |
| D11 | Mitra appends matching used-stock suggestions to WhatsApp replies | Done | Agent tool integration |
| D12 | HP and budget fields on Quick Add lead form | Done | Lead schema/model update |
| D13 | Auto-create stock_match tasks when leads or stock match | Done | `jobs/` matching logic |
| D14 | Open Graph meta tags on public stock listing page | Done | Web meta tags |
| D15 | Downloadable job card PDF with PWA button | Done | `fpdf2` integration |
| D16 | Parts inventory with auto-deduction on job card lines | Done | `models/parts_inventory.py`, `routers/parts.py` |

---

## Current Codebase Stats

| Metric | Count |
|--------|-------|
| Alembic migrations | 19 (0001–0019) |
| API routers | 24 modules |
| SQLAlchemy models | 30 files |
| Web pages | 18 routes |
| Python dependencies | 16 core + 5 dev |
| Node dependencies | 12 core + 10 dev |

## Database Schema (Tables via Models)

Account, AgentRun, AuditLog, TractorCatalogue, Post, Consent, Conversation, Customer, DealerModel, Dealer, Farmer, JobRun, KbChunk, KbDocument, LeadEvent, Lead, State, Message, OtpCode, OutboxItem, PartsInventory, EquipmentListing, FarmerConsent, ServiceJob, UsedStock, Task, FarmerBadge, User

## What's NOT Done Yet

- [ ] End-to-end tests (Playwright beyond smoke)
- [ ] Production deployment config (Dockerfile for API, cloud compose/k8s)
- [ ] Real WhatsApp BSP integration (interface exists, no live BSP connected)
- [ ] Real SMS provider integration
- [ ] LLM/embedding provider wiring (LangGraph agent scaffolded, no live LLM)
- [ ] Langfuse observability connection
- [ ] Sentry error tracking
- [ ] Razorpay payment integration
- [ ] Load testing
- [ ] Security audit
- [ ] Mobile-responsive polish pass on all pages
- [ ] CI/CD pipeline (GitHub Actions scaffolded in E0, needs updating)

## File Change Summary (For Agent Context)

### Recently Modified Areas
- **All API routers** — lint-fixed (ruff) in two passes (115 + 122 errors)
- **Farmer-side merged** — F0–F4 features merged to main
- **Dealer-side merged** — D1–D16 features merged to main

### Key Architectural Decisions
1. **RLS enforced at DB level** — not just app-level filtering
2. **Two DB roles** — owner for DDL, app for everything else
3. **Async everything** — asyncpg, async SQLAlchemy, async FastAPI
4. **Celery for background** — not FastAPI BackgroundTasks
5. **pgvector for search** — knowledge base and catalogue embeddings
6. **Offline-first PWA** — IndexedDB write queue, service worker
7. **Vendor interfaces** — WhatsApp BSP, SMS, LLM all behind adapters

---

*When switching agents: read this file + AGENTS.md. Those two docs = full context.*
