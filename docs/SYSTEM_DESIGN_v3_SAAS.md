# Agrodesk v3 — SaaS Platform System Design

**Scope:** Multi-dealer SaaS with onboarding, pricing tiers, usage limits, dealer-controlled agents/KB, and free farmer access.
**Builds on:** `SYSTEM_DESIGN.md` (v1 MVP) and existing codebase (D1–D33, P0–P2, F0–F4).
**Date:** 2026-12-14

---

## 1. Requirements

### 1.1 Functional

#### Dealer Onboarding
- Self-serve sign-up: dealer provides business details, gets a workspace
- Onboarding wizard collects all required inputs before workspace is usable
- Admin reviews and configures workspace (manual step for v1)
- Each dealer gets isolated tenant with own data, KB, agents, settings

#### Multi-Brand Support
- Indian tractor market has 20+ brands (Mahindra, TAFE, Swaraj, John Deere, Sonalika, etc.)
- Dealer may sell 1–5 brands; each brand has different models, specs, pricing
- KB and catalogue are per-dealer (same brand, different dealer = different pricing/schemes)

#### Dealer Control
- Owner/staff have full control over: AI agents (enable/disable, personality, language), knowledge base (upload/edit/delete docs), settings (business hours, service areas, staff roles)
- Each dealer's KB is isolated — no cross-tenant KB leakage

#### Pricing & Limits
- Three plans: Free (demo), Pro, Enterprise (placeholder names — editable later)
- Free tier: hard limits on key resources; features pause when exceeded (not deleted)
- Farmer-facing: free for farmers with cost-saving limits on AI usage

### 1.2 Non-Functional (SaaS additions)

| Dimension | Target |
|---|---|
| **Multi-tenancy** | 200 dealers at launch, design for 2000 |
| **Onboarding time** | Dealer workspace live < 24h (self-serve form + admin review) |
| **Billing cycle** | Monthly, INR, Razorpay |
| **Limit enforcement** | Soft warning at 80%, hard pause at 100% — no data loss |
| **Isolation** | Postgres RLS (already built), per-dealer KB, per-dealer agent config |

---

## 2. Architecture Overview

### 2.1 Updated Component Map

```
                        ┌─────────────────────────────────────┐
                        │         Agrodesk Platform           │
                        ├─────────────────────────────────────┤
                        │                                     │
  ┌──────────┐    REST  │  ┌───────────┐  ┌───────────────┐  │  ┌──────────────┐
  │Dealer PWA│◄────────►│  │ FastAPI   │  │ Subscription  │  │  │ Postgres 16  │
  │Next.js   │          │  │ (api)     │──│ & Usage       │──│──│ + pgvector   │
  └──────────┘          │  │           │  │ Middleware     │  │  │ + RLS        │
                        │  └─────┬─────┘  └───────────────┘  │  └──────────────┘
  ┌──────────┐  webhook │       │                             │  ┌──────────────┐
  │Gupshup   │─────────►│  ┌────▼─────┐  ┌───────────────┐  │  │ Redis        │
  │BSP / WA  │          │  │ Agent    │  │ Voice (Pipecat)│  │  │ broker+cache │
  └──────────┘          │  │ Workers  │  │ + Plivo SIP    │  │  │ + usage cnts │
                        │  └──────────┘  └───────────────┘  │  └──────────────┘
  ┌──────────┐    REST  │                                     │
  │Farmer PWA│◄────────►│  ┌──────────────────────────────┐  │  ┌──────────────┐
  │Next.js   │          │  │ Celery beat + workers        │  │  │ S3/R2        │
  └──────────┘          │  │ (outbox, planner, brief,     │  │  │ media/docs   │
                        │  │  maintenance, usage rollup)  │  │  └──────────────┘
  ┌──────────┐  PSTN    │  └──────────────────────────────┘  │
  │Plivo SIP │◄────────►│                                     │
  └──────────┘          └─────────────────────────────────────┘
```

### 2.2 Tenant Isolation (already built, extended)

```
Every dealer row → dealers.id = tenant boundary
  ├── RLS policies on ALL dealer-scoped tables (WHERE dealer_id = current_setting('app.dealer_id'))
  ├── JWT carries dealer_id → set on every request via middleware
  ├── KB documents + chunks scoped by dealer_id
  ├── Agent config scoped by dealer_id (NEW)
  ├── Usage counters scoped by dealer_id (NEW)
  └── Subscription scoped by dealer_id (NEW)

Farmer tables: NO dealer_id — cross-tenant by design
  ├── farmers, accounts, buying_interests → platform-wide
  ├── Routed to dealers via lead_routes (existing)
  └── Usage counted against the dealer who receives the lead
```

---

## 3. Dealer Onboarding

### 3.1 Onboarding Flow

```
Step 1: Sign Up (self-serve)
  └─ Phone OTP → Account created → redirected to onboarding wizard

Step 2: Onboarding Wizard (dealer fills)
  ├── Business Details
  │   ├── Dealership name *
  │   ├── Brands handled * (multi-select from known brands + "Other")
  │   ├── City, District, State * (from LGD picker)
  │   ├── Business type (authorized / multi-brand / exchange-only)
  │   ├── GST number (optional, needed for Pro/Enterprise invoicing)
  │   └── Default language (en/hi/mr)
  │
  ├── Contact & Hours
  │   ├── Owner name + phone *
  │   ├── WhatsApp business number (Gupshup embedded signup or manual)
  │   ├── Business hours * (day-wise open/close, closed days)
  │   └── Address (for farmer directions)
  │
  ├── Team Setup
  │   ├── Invite staff (name + phone + role) — optional, can do later
  │   └── Role explainer (owner/sales/service/recovery)
  │
  ├── Service Areas
  │   └── Pick tehsils dealer covers (reuse existing AreasSection)
  │
  └── Knowledge Base Seed
      ├── Upload product brochures / price lists (PDF/images)
      ├── OR: pick from brand catalogue templates
      └── Skip → empty KB, can add later

Step 3: Status = "pending_review"
  └─ Admin reviews → configures workspace → sets status = "active"
  └─ Dealer gets WhatsApp notification: "Your workspace is ready"

Step 4: First Login (workspace live)
  └─ Dashboard with setup checklist:
      □ Upload at least 3 KB documents
      □ Add your first staff member
      □ Set up WhatsApp (connect via Gupshup or bring own WABA)
      □ Add your first lead
```

### 3.2 Data Model — Onboarding Additions

```sql
-- Extend existing dealers table
ALTER TABLE dealers ADD COLUMN
  business_type VARCHAR(30) DEFAULT 'authorized',    -- authorized|multi_brand|exchange_only
  gst_number VARCHAR(15),
  address TEXT,
  onboarding_status VARCHAR(20) DEFAULT 'pending',   -- pending|pending_review|active|suspended|churned
  onboarding_completed_at TIMESTAMPTZ,
  plan_id UUID REFERENCES plans(id),
  trial_ends_at TIMESTAMPTZ,                         -- 14-day free trial for Pro
  setup_checklist JSONB DEFAULT '{}';                 -- tracks first-time setup steps
```

### 3.3 API Endpoints — Onboarding

```
POST /v1/onboarding/start              # Create dealer + owner from wizard data
PUT  /v1/onboarding/business-details   # Update business info
PUT  /v1/onboarding/contact-hours      # Update contact + hours
PUT  /v1/onboarding/service-areas      # Set service areas
POST /v1/onboarding/invite-staff       # Invite team members
POST /v1/onboarding/upload-kb          # Upload initial KB docs
POST /v1/onboarding/submit             # Submit for review (pending → pending_review)

# Admin
GET  /v1/admin/onboarding/pending      # List pending dealer reviews
POST /v1/admin/onboarding/{id}/approve  # Approve → active
POST /v1/admin/onboarding/{id}/reject   # Reject with reason
```

---

## 4. Pricing Plans & Usage Limits

### 4.1 Plan Definitions

```
┌─────────────────────┬──────────────┬──────────────┬──────────────┐
│ Feature             │ Free (Demo)  │ Pro          │ Enterprise   │
├─────────────────────┼──────────────┼──────────────┼──────────────┤
│ Price               │ ₹0/mo        │ ₹2,999/mo    │ ₹7,999/mo    │
│                     │              │ (₹29,990/yr) │ (₹79,990/yr) │
├─────────────────────┼──────────────┼──────────────┼──────────────┤
│ Staff members       │ 2            │ 10           │ Unlimited    │
│ Leads / month       │ 20           │ 500          │ Unlimited    │
│ Customers           │ 50           │ 2,000        │ Unlimited    │
│ WhatsApp msgs / mo  │ 100          │ 5,000        │ 20,000       │
│ AI agent calls / mo │ 0            │ 200          │ 1,000        │
│ Voice calls / mo    │ 0            │ 100          │ 500          │
│ KB documents        │ 5            │ 100          │ 500          │
│ KB storage (MB)     │ 10           │ 500          │ 2,000        │
│ Stock listings      │ 10           │ 200          │ Unlimited    │
│ Service jobs / mo   │ 10           │ 300          │ Unlimited    │
│ Media storage (MB)  │ 50           │ 2,000        │ 10,000       │
│ Audit log retention │ 7 days       │ 90 days      │ 365 days     │
│ Analytics           │ Basic        │ Full         │ Full+Export  │
├─────────────────────┼──────────────┼──────────────┼──────────────┤
│ AI Agents (all 3 in v1)│            │              │              │
│  Mitra (Sales)      │ ✗            │ ✓            │ ✓            │
│  Recovery Agent     │ ✗            │ ✓            │ ✓            │
│  Service Agent      │ ✗            │ ✓            │ ✓            │
│  Voice Agents       │ ✗            │ ✓ (All 3)   │ ✓ (All 3)   │
├─────────────────────┼──────────────┼──────────────┼──────────────┤
│ WhatsApp            │              │              │              │
│  Inbox              │ ✓            │ ✓            │ ✓            │
│  Templates          │ 2            │ 10           │ Unlimited    │
│  Bulk messaging     │ ✗            │ ✗            │ ✓            │
├─────────────────────┼──────────────┼──────────────┼──────────────┤
│ Owner daily brief   │ ✗            │ ✓            │ ✓            │
│ PDF exports         │ ✗            │ ✓            │ ✓            │
│ CSV import/export   │ ✗            │ ✓            │ ✓            │
│ Farmer lead routing │ ✗            │ ✓            │ ✓ (priority) │
│ Community access    │ ✗            │ ✓            │ ✓            │
│ API access          │ ✗            │ ✗            │ ✓            │
│ Support             │ Docs only    │ Chat         │ Dedicated    │
└─────────────────────┴──────────────┴──────────────┴──────────────┘

Notes:
- These are SAMPLE plans. Edit later via admin panel or DB.
- Free tier = demo + small-scale testing. No AI, no voice, no exports.
- Pro = one real dealer with full Mitra. Voice = Mitra only.
- Enterprise = multi-location dealer chains. All 3 voice agents.
- WhatsApp message costs (Meta conversation fees + Gupshup markup) are pass-through, not included.
- Voice call costs (Plivo per-min + Sarvam per-min) are pass-through above plan limit.
```

### 4.2 Farmer Limits (Free)

```
┌──────────────────────────┬────────────┐
│ Feature                  │ Free Limit │
├──────────────────────────┼────────────┤
│ Stock browsing           │ Unlimited  │
│ Buying interests / month │ 3          │
│ Community posts / month  │ 5          │
│ Community replies / month│ 20         │
│ Rental listings          │ 2          │
│ Rental bookings / month  │ 5          │
│ AI-assisted chat / month │ 10 msgs    │
│ Trust badge accrual      │ ✓          │
│ Profile + tractor record │ ✓          │
└──────────────────────────┴────────────┘

Notes:
- Farmer features are FREE — limits exist only to control AI/infra costs
- Stock browsing is unlimited (read-only, no AI cost)
- AI chat = Shivar / Mitra farmer-facing conversations
- Upgrade path: none for now. Revisit when farmer engagement proves value.
```

### 4.3 Data Model — Plans & Usage

```sql
-- Plan definitions (admin-managed, rarely changes)
CREATE TABLE plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(30) UNIQUE NOT NULL,          -- 'free', 'pro', 'enterprise'
    name VARCHAR(100) NOT NULL,
    price_monthly_paise BIGINT NOT NULL,        -- ₹2999 = 299900 paise
    price_yearly_paise BIGINT,                  -- annual discount
    limits JSONB NOT NULL,                      -- {"leads_per_month": 500, ...}
    features JSONB NOT NULL,                    -- {"mitra_agent": true, ...}
    active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Dealer's subscription state
CREATE TABLE subscriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id) ON DELETE CASCADE,
    plan_id UUID NOT NULL REFERENCES plans(id),
    status VARCHAR(20) NOT NULL DEFAULT 'active',  -- active|past_due|paused|cancelled
    billing_cycle VARCHAR(10) NOT NULL DEFAULT 'monthly',  -- monthly|yearly
    current_period_start TIMESTAMPTZ NOT NULL,
    current_period_end TIMESTAMPTZ NOT NULL,
    razorpay_subscription_id VARCHAR(100),
    razorpay_customer_id VARCHAR(100),
    cancelled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(dealer_id)  -- one active subscription per dealer
);

-- Monthly usage counters (rolled up nightly, checked on every write)
CREATE TABLE usage_counters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id) ON DELETE CASCADE,
    period_start DATE NOT NULL,                -- first day of the month
    counters JSONB NOT NULL DEFAULT '{}',      -- {"leads": 42, "wa_messages": 230, ...}
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(dealer_id, period_start)
);

-- Farmer usage counters (lighter — per account, per month)
CREATE TABLE farmer_usage_counters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    period_start DATE NOT NULL,
    counters JSONB NOT NULL DEFAULT '{}',
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(account_id, period_start)
);

-- Usage events (for detailed billing / audit — append-only)
CREATE TABLE usage_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID REFERENCES dealers(id) ON DELETE CASCADE,
    account_id UUID REFERENCES accounts(id) ON DELETE SET NULL,
    event_type VARCHAR(50) NOT NULL,           -- 'lead_created', 'wa_message_sent', etc.
    quantity INTEGER NOT NULL DEFAULT 1,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_usage_events_dealer_period ON usage_events(dealer_id, created_at);
```

### 4.4 Usage Tracking Flow

```
Request comes in (e.g. POST /v1/leads)
  │
  ├── 1. Auth middleware sets dealer_id (existing)
  │
  ├── 2. Usage middleware checks:
  │      ├── Get dealer's plan limits (cached in Redis, 5 min TTL)
  │      ├── Get current month counters (Redis, write-through to PG)
  │      ├── Is this operation limited? (map: endpoint → counter key)
  │      │
  │      ├── counter < limit → ALLOW, increment counter
  │      ├── counter >= 80% of limit → ALLOW + add X-Usage-Warning header
  │      └── counter >= limit → REJECT 429 "plan_limit_reached"
  │             └── Response includes: which limit, current count, plan name, upgrade URL
  │
  ├── 3. Business logic executes normally
  │
  └── 4. Post-response: log usage_event (async, non-blocking)

Nightly Celery job:
  └── Flush Redis counters to usage_counters table
  └── Generate billing line items for pass-through costs
  └── Send 80% warning WhatsApp to dealer owner (once per limit per period)
```

### 4.5 Limit Enforcement Map

```python
LIMIT_MAP = {
    # endpoint_pattern          → (counter_key,     plan_limit_key)
    "POST /v1/leads":           ("leads",           "leads_per_month"),
    "POST /v1/leads/import":    ("leads",           "leads_per_month"),  # count = rows imported
    "POST /v1/inbox/*/reply":   ("wa_messages",     "wa_messages_per_month"),
    "POST /v1/inbox/*/reply-*": ("wa_messages",     "wa_messages_per_month"),
    "POST /v1/stock":           ("stock_listings",  "stock_listings"),    # lifetime, not monthly
    "POST /v1/stock/import":    ("stock_listings",  "stock_listings"),
    "POST /v1/service/jobs":    ("service_jobs",    "service_jobs_per_month"),
    "POST /v1/users":           ("staff_members",   "staff_members"),     # lifetime
    "POST /v1/kb/documents":    ("kb_documents",    "kb_documents"),      # lifetime
    # Agent and voice calls tracked internally, not per-endpoint
}

# Feature gates (checked at feature entry, not per-request)
FEATURE_GATES = {
    "mitra_agent":      "features.mitra_agent",
    "recovery_agent":   "features.recovery_agent",
    "service_agent":    "features.service_agent",
    "voice_calls":      "features.voice_calls",
    "owner_brief":      "features.owner_brief",
    "pdf_export":       "features.pdf_export",
    "csv_import":       "features.csv_import",
    "farmer_routing":   "features.farmer_routing",
    "community":        "features.community",
    "api_access":       "features.api_access",
}
```

### 4.6 What "Paused" Means (Free Tier Limit Reached)

```
When a Free tier dealer hits a limit:
  ├── Data is NOT deleted
  ├── Existing features keep working in read-only mode
  ├── New writes for that resource are blocked (429)
  ├── Dashboard shows a banner: "You've reached your free plan limit for [X]"
  ├── Clear upgrade CTA with plan comparison
  └── Resumes next billing period (month reset) OR on upgrade

Specifically:
  ├── Leads maxed → can't add new leads, existing leads + tasks work normally
  ├── WA messages maxed → inbox is read-only, can't send replies
  ├── Stock maxed → can't add new, existing stock visible + manageable
  ├── KB maxed → can't upload, existing KB still used by agents
  └── Staff maxed → can't invite, existing staff work normally
```

---

## 5. Dealer Agent Control — Personas, Guardrails & Personalization

### 5.1 Design Philosophy — Agents as Team Members

```
Goal: Dealers and farmers should feel like they're working with real people,
      not chatbots. Each agent is a "team member" with a name, face, personality.

┌─────────────────────────────────────────────────────────────────────┐
│  Agrodesk's Playful Theme → Agents Have Character                  │
│                                                                     │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐                   │
│  │  🧑‍💼 Mitra  │  │  💰 Vasuli │  │  🛠️ Sahay  │                   │
│  │  Sales      │  │  Recovery   │  │  Service    │                   │
│  │  Agent      │  │  Agent      │  │  Agent      │                   │
│  │            │  │            │  │            │                   │
│  │ "Your best │  │ "Gentle    │  │ "Always    │                   │
│  │  salesman" │  │  reminder" │  │  there to  │                   │
│  │            │  │            │  │  help"     │                   │
│  └────────────┘  └────────────┘  └────────────┘                   │
│                                                                     │
│  Each gets:                                                        │
│    ✓ Character avatar (illustrated, not photo-real)                │
│    ✓ Default personality (dealer can customize)                     │
│    ✓ Dedicated page in PWA (like a team member profile)            │
│    ✓ Activity feed ("Mitra closed 3 leads today")                  │
│    ✓ Performance stats (calls made, leads converted, dues recovered)│
│    ✓ Task assignment interface (manual or auto)                    │
│    ✓ Conversation history (like a CRM for the agent)               │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 Agent Persona Defaults

```
┌──────────────┬──────────────────┬──────────────────┬──────────────────┐
│              │ Mitra (Sales)    │ Vasuli (Recovery)│ Sahay (Service)  │
├──────────────┼──────────────────┼──────────────────┼──────────────────┤
│ Default name │ Mitra            │ Vasuli           │ Sahay            │
│ Meaning      │ "Friend" (Hindi) │ "Collection"     │ "Helper" (Hindi) │
│ Avatar style │ Confident, smart │ Firm but warm    │ Friendly, calm   │
│ Tone default │ Enthusiastic     │ Polite-firm      │ Patient-helpful  │
│ Tagline      │ "Your best       │ "Gentle but      │ "Always here     │
│              │  salesman"       │  persistent"     │  to help"        │
│ Primary color│ Green (growth)   │ Amber (caution)  │ Blue (trust)     │
├──────────────┼──────────────────┼──────────────────┼──────────────────┤
│ Dealer can   │                  │                  │                  │
│ customize:   │ ✓ Name           │ ✓ Name           │ ✓ Name           │
│              │ ✓ Greeting       │ ✓ Greeting       │ ✓ Greeting       │
│              │ ✓ Tone           │ ✓ Tone           │ ✓ Tone           │
│              │ ✓ Language       │ ✓ Language       │ ✓ Language       │
│              │ ✓ Avatar (later) │ ✓ Avatar (later) │ ✓ Avatar (later) │
└──────────────┴──────────────────┴──────────────────┴──────────────────┘

Farmer sees: "Hi! I'm Mitra from [Dealer Name]. Looking for a tractor?"
  → feels like talking to a real person at the dealership
  → not "You are chatting with an AI assistant"
```

### 5.3 Guardrails — Two Layers

```
Layer 1: Agrodesk Platform Guardrails (non-overridable)
  ├── No hate speech / harassment / threats
  ├── No medical / legal / financial advice
  ├── No competitor comparison unless from verified KB data
  ├── No pricing promises (always "contact dealer for final price")
  ├── Recording consent disclaimer on every voice call
  ├── Customer opt-out respected immediately (DND list)
  ├── Handoff to human after max_turns (default 10)
  ├── No calls outside business hours
  ├── Call frequency limits (cool-off between same customer)
  └── Sensitive data masking in logs (phone numbers, Aadhaar)

Layer 2: Dealer Guardrails (customizable from /settings/agents)
  ├── KB Visibility Controls:
  │   ├── Hide specific KB documents from agent context
  │   ├── Mark docs as "internal only" (agent won't share with customers)
  │   ├── Price list visibility: show/hide/show-range-only
  │   ├── Stock visibility: show-all / hide-sold / hide-reserved
  │   └── Competitor info: share / don't share / redirect to owner
  │
  ├── Topic Controls:
  │   ├── Blocked topics (agent refuses and hands off to human)
  │   ├── Sensitive topics (agent responds carefully, flags for review)
  │   └── Custom handoff keywords ("talk to owner", "file complaint")
  │
  ├── Behavior Controls:
  │   ├── Auto-offer discount: never / ask-owner / within-range
  │   ├── Negotiation style: firm-price / flexible / redirect-to-owner
  │   ├── Follow-up aggressiveness: gentle(1x) / moderate(2x) / persistent(3x)
  │   └── Escalation threshold: turns before handoff (1-20, default 10)
  │
  └── Voice Controls:
      ├── Max call duration (1-10 min)
      ├── Auto-call schedule (business hours subset)
      ├── Max calls per day per agent
      └── Cool-off period (hours between calls to same customer)
```

### 5.4 Per-Dealer Agent Configuration — Data Model

```sql
CREATE TABLE dealer_agent_config (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id) ON DELETE CASCADE,
    agent_type VARCHAR(30) NOT NULL,  -- 'mitra'|'recovery'|'service'
    enabled BOOLEAN NOT NULL DEFAULT FALSE,

    -- Persona
    display_name VARCHAR(100),                  -- "Ravi" instead of default "Mitra"
    avatar_url VARCHAR(500),                    -- custom avatar (future; default per type)
    tagline VARCHAR(200),                       -- shown on agent profile page
    greeting_template TEXT,                     -- custom first message
    language_preference VARCHAR(10) DEFAULT 'hi',
    tone VARCHAR(30) DEFAULT 'professional',    -- enthusiastic|professional|friendly|formal|polite_firm|patient

    -- Guardrails — KB visibility
    hidden_kb_doc_ids JSONB DEFAULT '[]',       -- doc IDs agent cannot access
    internal_only_doc_ids JSONB DEFAULT '[]',   -- docs agent can read but not share
    price_visibility VARCHAR(20) DEFAULT 'show', -- show|hide|range_only
    stock_visibility VARCHAR(20) DEFAULT 'all',  -- all|hide_sold|hide_reserved
    competitor_policy VARCHAR(20) DEFAULT 'redirect', -- share|hide|redirect

    -- Guardrails — behavior
    blocked_topics JSONB DEFAULT '[]',
    sensitive_topics JSONB DEFAULT '[]',
    handoff_keywords JSONB DEFAULT '[]',
    max_turns_before_handoff INTEGER DEFAULT 10,
    negotiation_style VARCHAR(20) DEFAULT 'redirect', -- firm|flexible|redirect
    followup_level VARCHAR(10) DEFAULT 'moderate',    -- gentle|moderate|persistent
    auto_discount_policy VARCHAR(20) DEFAULT 'never',  -- never|ask_owner|within_range
    discount_range_pct SMALLINT DEFAULT 0,

    -- Voice-specific (Pipecat)
    voice_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    voice_language VARCHAR(10) DEFAULT 'hi',
    tts_voice_id VARCHAR(100),                  -- specific voice from Sarvam
    call_disclaimer_text TEXT,
    max_call_duration_sec INTEGER DEFAULT 300,

    -- Auto-assign
    auto_assign_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    auto_assign_schedule JSONB,
    max_auto_calls_per_day INTEGER DEFAULT 20,
    cool_off_hours INTEGER DEFAULT 24,

    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(dealer_id, agent_type)
);

-- Platform guardrails (Agrodesk-managed, not dealer-editable)
CREATE TABLE platform_guardrails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE,          -- 'no_hate', 'no_medical_advice', etc.
    description TEXT,
    rule_type VARCHAR(20) NOT NULL,             -- 'block'|'warn'|'mask'|'limit'
    rule_config JSONB NOT NULL DEFAULT '{}',    -- type-specific config
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);
```

### 5.5 Per-Dealer Knowledge Base (Already Built, Extended)

```
Existing:
  ├── kb_documents (dealer_id scoped, RLS enforced)
  ├── kb_chunks (dealer_id scoped, embeddings in JSONB)
  └── kb_service.search() filters by dealer_id automatically

Extended for SaaS + guardrails:
  ├── Storage quota check on upload (plan limit: kb_storage_mb)
  ├── Document count check on create (plan limit: kb_documents)
  ├── Shared catalogue templates (dealer_id = NULL → platform-wide)
  │   └── Brand brochures, model specs from TractorCatalogue
  │   └── Dealer can "clone" a shared doc into their KB (gets their dealer_id)
  ├── KB quality score per dealer (% docs verified, avg chunk freshness)
  │
  └── NEW: Per-document agent visibility:
      ├── kb_documents.agent_visible BOOLEAN DEFAULT TRUE
      ├── kb_documents.internal_only BOOLEAN DEFAULT FALSE
      ├── Agent RAG query adds: WHERE agent_visible = TRUE
      ├── If internal_only: agent reads for context but never quotes/shares
      └── Dealer toggles from KB management page (existing /settings/kb)
```

### 5.6 Agent Settings PWA — Dedicated Pages

```
/team (new section — agents presented as team members)
  │
  ├── Team Overview (cards with avatars, status, today's stats)
  │   ┌──────────────────────────────────────────────────┐
  │   │  👋 Your Team                                     │
  │   │                                                    │
  │   │  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
  │   │  │ 🧑‍💼       │  │ 💰       │  │ 🛠️       │       │
  │   │  │ Mitra    │  │ Vasuli   │  │ Sahay    │       │
  │   │  │ ●Active  │  │ ●Active  │  │ ○Off     │       │
  │   │  │          │  │          │  │          │       │
  │   │  │ 12 calls │  │ ₹45k     │  │ —        │       │
  │   │  │ 3 leads  │  │ recovered│  │          │       │
  │   │  │ today    │  │ today    │  │          │       │
  │   │  └──────────┘  └──────────┘  └──────────┘       │
  │   └──────────────────────────────────────────────────┘
  │
  ├── /team/mitra (dedicated agent page)
  │   ├── Hero: Avatar + name + tagline + enable/disable toggle
  │   ├── Tab: Activity (recent calls, messages, outcomes)
  │   ├── Tab: Performance (leads generated, conversion rate, avg call time)
  │   ├── Tab: Tasks (pending assignments, queue, manual assign button)
  │   ├── Tab: Settings
  │   │   ├── Personality: name, greeting, tone, language
  │   │   ├── Guardrails: KB visibility, blocked/sensitive topics, negotiation
  │   │   ├── Voice: enable, language, voice, schedule, limits
  │   │   └── Auto-assign: enable, schedule, daily limit, cool-off
  │   └── Tab: Conversations (chat/call history with customers)
  │
  ├── /team/vasuli (same structure, recovery-specific defaults)
  │
  └── /team/sahay (same structure, service-specific defaults)

Farmer-facing experience:
  ├── Farmer never sees "AI" or "bot" label
  ├── WhatsApp: "Hi! I'm Mitra from Sharma Tractors. 🚜"
  ├── Voice: "[Disclaimer] Hi, main Mitra bol raha hoon Sharma Tractors se..."
  ├── Farmer can ask: "Let me talk to the owner" → handoff
  └── Consistent persona across WhatsApp + voice (same name, same personality)
```

### 5.7 Personalization — Making It Feel Human

```
For Dealers:
  ├── Agent = team member metaphor throughout UI
  │   ├── "Assign task to Mitra" not "Create automation rule"
  │   ├── "Mitra is working on 5 leads" not "5 leads in AI queue"
  │   ├── "Vasuli recovered ₹12,000 today" not "₹12,000 auto-collected"
  │   └── Agent activity in dashboard feed like staff activity
  │
  ├── Agent learns dealer's style over time (future):
  │   ├── Tracks which responses dealer approves vs edits
  │   ├── Adapts tone and product emphasis per dealer
  │   └── Suggests KB improvements based on common questions
  │
  └── Notifications from agents:
      ├── "Mitra: Got a hot lead! Customer wants Mahindra 575 DI."
      ├── "Vasuli: Ramesh Patil promised to pay ₹5,000 by Friday."
      └── "Sahay: Service reminder sent to 12 customers for this week."

For Farmers:
  ├── Agents remember context across conversations
  │   ├── "Welcome back! Last time you asked about Swaraj 744."
  │   ├── Preferred language auto-detected and remembered
  │   └── Farm details used in recommendations ("For your 5-acre farm...")
  │
  ├── Natural conversation flow:
  │   ├── Hindi/Marathi mixed naturally (code-switching)
  │   ├── Agricultural terminology in local dialect
  │   ├── Understands voice commands in rural accent (Sarvam trained on Indian data)
  │   └── Respects cultural context (festivals, harvest seasons, mandi prices)
  │
  └── Personal touch:
      ├── Greeting uses farmer's name + village
      ├── Seasonal relevance ("Rabi season coming, planning to upgrade?")
      ├── Follow-ups feel like a friend checking in, not a robot pinging
      └── Voice calls match regional accent/dialect when possible
```

### 5.8 Agent Improvement — Feedback Loop & Versioning

```
Version-by-Version Improvement Roadmap:

v1.0 (build now):
  ├── Prompt templates per agent type (mitra/vasuli/sahay)
  ├── Dealer config injected into system prompt
  ├── KB context via RAG
  └── Versioned prompts stored in DB (prompt_version on agent_config)

v1.1:
  ├── Dealer rates agent responses: 👍/👎
  ├── Dealer can edit/rewrite agent response → stored as example
  ├── Top-rated conversations → auto-curated few-shot examples
  └── Agent prompt includes best 5 examples for context

v1.2:
  ├── Prompt versioning with A/B testing
  ├── Dashboard: "prompt_v3 got 15% more 👍 than v2"
  └── Auto-promote winning prompt version

v2.0:
  ├── RAG over past successful conversations
  ├── "What worked for similar question at this dealer?"
  └── Dealer corrections become implicit training data

v3.0+ (see §5.9 Reinforcement Learning):
  ├── RLHF on collected preference data
  ├── Fine-tune smaller model for routine queries
  └── Hybrid routing: fine-tuned (80% cheap) + Claude (20% complex)
```

#### Data Model — Feedback & Examples

```sql
-- Dealer rates and corrects agent responses
CREATE TABLE agent_feedback (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id),
    agent_type VARCHAR(30) NOT NULL,
    conversation_id UUID NOT NULL,
    message_id UUID NOT NULL,
    rating SMALLINT,                -- +1 / -1 (thumbs up/down)
    dealer_edit TEXT,               -- dealer's rewritten version (if edited)
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Curated few-shot examples per dealer
CREATE TABLE dealer_agent_examples (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id),
    agent_type VARCHAR(30) NOT NULL,
    customer_message TEXT NOT NULL,
    ideal_response TEXT NOT NULL,
    context_tags JSONB DEFAULT '[]',   -- 'pricing','complaint','followup','negotiation'
    source VARCHAR(20) DEFAULT 'manual', -- manual|auto_curated|dealer_edit
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT now()
);

-- Prompt versions for A/B testing
CREATE TABLE agent_prompt_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_type VARCHAR(30) NOT NULL,
    version VARCHAR(10) NOT NULL,       -- 'v1.0', 'v1.1', etc.
    system_prompt TEXT NOT NULL,
    change_notes TEXT,
    is_active BOOLEAN DEFAULT FALSE,    -- currently deployed version
    is_candidate BOOLEAN DEFAULT FALSE, -- A/B test candidate
    traffic_pct SMALLINT DEFAULT 0,     -- % traffic for A/B (0 = inactive, 100 = full)
    positive_rate REAL,                 -- calculated from agent_feedback
    total_conversations INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT now(),
    UNIQUE(agent_type, version)
);
```

### 5.9 Reinforcement Learning Strategy

```
Can we apply RL to Agrodesk agents? YES — but the right kind at the right time.

┌─────────────────────────────────────────────────────────────────────┐
│  RL Spectrum for LLM Agents                                        │
│                                                                     │
│  Simple ◄──────────────────────────────────────────────► Complex    │
│                                                                     │
│  Heuristic   Reward      RLHF        DPO/ORPO      Full PPO       │
│  Scoring     Filtering   (human      (direct       (train own     │
│  (v1)        (v1.1)      feedback)   preference)    policy)        │
│                          (v2)        (v3)           (v4+)          │
└─────────────────────────────────────────────────────────────────────┘
```

#### Phase 1: Heuristic Reward Signals (v1 — build now, free)

```
No ML needed. Just measure outcomes.

Mitra (Sales):
  reward = +1 if lead created
  reward = +2 if lead → test_drive_scheduled
  reward = +3 if lead → deal_closed
  reward = -1 if customer opted out / complained
  reward = -1 if handoff requested (agent couldn't handle)

Vasuli (Recovery):
  reward = +1 if payment promise made
  reward = +3 if payment actually received
  reward = -1 if customer complained / blocked
  reward = -2 if escalated to legal threat (bad UX)

Sahay (Service):
  reward = +1 if issue resolved (customer confirmed)
  reward = +2 if service job booked
  reward = -1 if unresolved after 3 follow-ups
  reward = -1 if customer escalated to owner

How to use:
  ├── Score every conversation with these heuristics
  ├── Dashboard: "Mitra's avg reward score this week: +1.3"
  ├── High-reward conversations → auto-curate as few-shot examples
  ├── Low-reward conversations → flag for dealer review
  └── Trend: "Mitra improved from +0.8 to +1.3 over 4 weeks"
```

#### Phase 2: Reward-Filtered Prompting (v1.1 — cheap, effective)

```
Use heuristic rewards to filter which examples go into prompt.

Before responding:
  1. Find 5 similar past conversations (embedding similarity)
  2. Filter: only conversations with reward > 0
  3. Rank by reward score (highest first)
  4. Inject top-3 as few-shot examples in system prompt

Result: Agent naturally mimics successful conversations.
No training needed. Just smarter retrieval.
```

#### Phase 3: RLHF via Preference Data (v2 — when you have 1000+ ratings)

```
Use dealer 👍/👎 as human preference signal.

Data format (DPO-ready):
  {
    "prompt": "Customer: What's the price of Mahindra 575?",
    "chosen": "Great choice! The Mahindra 575 DI starts at ₹6.5L...",   # 👍
    "rejected": "The price depends on many factors. Contact dealer..."    # 👎
  }

Two paths:
  A) DPO/ORPO fine-tune (if using open model like Llama 3):
     ├── Direct Preference Optimization — single training pass
     ├── No reward model needed (simpler than PPO)
     ├── Works with 1000-5000 preference pairs
     └── Cost: ~$50-100 per fine-tune run on cloud GPU

  B) Constitutional AI style (if staying on Claude):
     ├── Use preference data to write better system prompts
     ├── "Dealers prefer responses that: give price ranges, mention EMI,
     │    use local language for greetings, end with a CTA"
     ├── Auto-generate prompt rules from preference patterns
     └── No model training — just smarter prompting from data
```

#### Phase 4: Hybrid Model with RL-Tuned Router (v3+)

```
When you have enough data (10k+ conversations rated):

┌────────────────────────────────────────────────────────┐
│                   Smart Router                          │
│                                                        │
│  Classify incoming message:                            │
│    routine (FAQ, price, stock check) → fine-tuned Llama│
│    complex (negotiation, complaint)  → Claude           │
│    sensitive (legal, refund)         → human handoff    │
│                                                        │
│  Router itself trained on:                             │
│    conversation outcomes (reward signals)               │
│    which model gave better responses (A/B data)        │
│    handoff success rate                                 │
└────────────────────────────────────────────────────────┘

Fine-tuned small model (Llama 3 8B / Mistral 7B):
  ├── Trained on 10k+ high-reward Agrodesk conversations
  ├── Handles 70-80% of queries at ~₹0.10/call (vs ₹5/call Claude)
  ├── 10x cost reduction on routine queries
  └── DPO fine-tuned with dealer preference data

Claude stays for:
  ├── Complex multi-turn negotiations
  ├── Edge cases not in training data
  ├── New dealer with no fine-tuning data yet
  └── Quality benchmark (compare fine-tuned vs Claude periodically)
```

#### Data Collection Plan (start from v1 day 1)

```
Every conversation automatically collects:

agent_conversations:
  ├── dealer_id, agent_type, customer_id
  ├── channel (whatsapp|voice)
  ├── messages[] (role, content, timestamp)
  ├── prompt_version used
  ├── outcome (lead_created, payment_received, resolved, escalated, etc.)
  ├── heuristic_reward (auto-calculated from outcome)
  ├── dealer_rating (👍/👎 when given)
  ├── dealer_edits[] (corrected messages)
  └── metadata (duration, turns, handoff, language)

This data feeds ALL future RL phases.
Collecting from day 1 = 6 months of data by the time you need it.
```

---

## 6. Subscription & Billing

### 6.1 Billing Flow

```
Dealer signs up
  │
  ├── Auto-assigned "Free" plan
  ├── Can use immediately (within free limits)
  │
  ├── Clicks "Upgrade to Pro"
  │   ├── Razorpay Checkout opens (hosted page)
  │   ├── Collects payment method (card/UPI/netbanking)
  │   ├── Creates Razorpay Subscription (recurring)
  │   ├── Webhook: subscription.activated → update our subscription row
  │   └── Limits immediately raised to Pro
  │
  ├── Monthly renewal
  │   ├── Razorpay charges automatically
  │   ├── Webhook: invoice.paid → extend period_end
  │   ├── Webhook: invoice.payment_failed → status = past_due
  │   │   └── Grace: 7 days. If still unpaid → pause features (read-only like free limit)
  │   └── Webhook: subscription.cancelled → downgrade to free limits
  │
  └── Downgrade
      ├── Keeps data (no deletion)
      ├── Excess resources become read-only (can't add new, can manage existing)
      └── e.g. 15 staff on Enterprise → downgrade to Pro (10 limit)
           └── All 15 keep access, but can't invite #16
```

### 6.2 API Endpoints — Billing

```
GET  /v1/dealer/subscription           # Current plan, usage, limits
GET  /v1/dealer/subscription/plans     # Available plans for upgrade/downgrade
POST /v1/dealer/subscription/checkout  # Generate Razorpay checkout URL
POST /v1/dealer/subscription/cancel    # Request cancellation (end of period)
GET  /v1/dealer/subscription/invoices  # Past invoices
POST /v1/dealer/subscription/portal    # Razorpay customer portal URL

# Admin
GET  /v1/admin/subscriptions           # All dealer subscriptions
PUT  /v1/admin/subscriptions/{id}      # Override plan/limits (custom deals)

# Webhooks
POST /v1/webhooks/razorpay             # subscription.*, invoice.*, payment.*
```

---

## 7. WhatsApp BSP — Gupshup

### 7.1 Why Gupshup over Cloud API Direct

```
Problem with Cloud API direct:
  ├── Onboarding friction: Meta Business verification takes days/weeks
  ├── Template approval: 1-5 days via Meta direct
  ├── Each dealer must create Meta Business account manually
  ├── No programmatic WABA creation for multi-tenant SaaS
  └── Webhook management per WABA is complex

Gupshup solves:
  ├── Partner API: create WABA + onboard dealer programmatically
  ├── Embedded signup: dealer onboards inside Agrodesk UI (iframe)
  ├── Template approval: 2-4 hours
  ├── Multi-WABA management under single Gupshup partner account
  ├── India #1 BSP — 45,000+ businesses
  ├── Auto-fallback: WhatsApp → SMS
  └── OTP templates pre-approved
```

### 7.2 Architecture — Multi-Tenant WhatsApp

```
┌────────────────────────────────────────────────────────┐
│                    Agrodesk API                         │
│                                                        │
│  WhatsAppService.send(dealer_id, to, template, params) │
│         │                                              │
│         ▼                                              │
│  ┌─────────────────────┐                               │
│  │  GupshupProvider     │  ← replaces CloudApiProvider │
│  │                     │                               │
│  │  resolve_credentials(dealer_id):                    │
│  │    if dealer.waba_id:                               │
│  │      → use dealer's Gupshup app credentials         │
│  │    else:                                            │
│  │      → use Agrodesk default Gupshup credentials     │
│  │                     │                               │
│  │  send_message()     │                               │
│  │  send_template()    │                               │
│  │  send_otp()         │                               │
│  └────────┬────────────┘                               │
└───────────┼────────────────────────────────────────────┘
            │ HTTPS
            ▼
┌──────────────────────┐     ┌──────────────────────────┐
│  Gupshup API         │────►│  WhatsApp (Meta)          │
│                      │     │                          │
│  Partner account:    │     │  Agrodesk WABA (default) │
│    Agrodesk master   │     │  Dealer WABA (BYOWABA)   │
│                      │     │                          │
│  Webhook → Agrodesk  │◄────│  Incoming messages        │
│  /v1/webhooks/       │     │                          │
│  gupshup             │     │                          │
└──────────────────────┘     └──────────────────────────┘
```

### 7.3 Two Modes

```
Mode 1: Agrodesk Default (Free / starter dealers)
  ├── All messages sent from Agrodesk's WhatsApp number
  ├── Agrodesk name + logo on messages
  ├── Cost: Agrodesk pays (included in plan limits)
  ├── Dealer identified by conversation context / CRM
  └── Setup: zero — works immediately on dealer activation

Mode 2: Dealer BYOWABA (Pro / Enterprise)
  ├── Messages sent from dealer's own WhatsApp number
  ├── Dealer's business name + logo
  ├── Green tick verification possible
  ├── Cost: Dealer pays Gupshup directly
  ├── Setup via Gupshup embedded signup in Agrodesk settings:
  │   1. Dealer clicks "Connect own WhatsApp" in /settings/whatsapp
  │   2. Gupshup embedded signup opens (iframe)
  │   3. Dealer creates/links Meta Business account
  │   4. Phone number verified
  │   5. Display name + logo submitted for Meta review
  │   6. Gupshup Partner API returns WABA credentials
  │   7. Agrodesk stores encrypted credentials in dealer row
  └── Webhook routing: Gupshup → Agrodesk → match by phone_number_id → dealer
```

### 7.4 Data Model — WhatsApp Config

```sql
-- Extend existing dealers table
ALTER TABLE dealers ADD COLUMN
  wa_provider VARCHAR(20) DEFAULT 'agrodesk',  -- 'agrodesk' | 'byowaba'
  gupshup_app_id VARCHAR(100),                 -- Dealer's Gupshup app ID (null = use default)
  gupshup_api_key TEXT,                        -- Encrypted Gupshup API key
  waba_id VARCHAR(100),                        -- WhatsApp Business Account ID
  waba_phone_number_id VARCHAR(100);           -- Cloud API phone number ID
```

### 7.5 API Endpoints — WhatsApp Setup

```
# Dealer WhatsApp settings
GET  /v1/dealer/whatsapp/config          # Current WA config (mode, number, status)
POST /v1/dealer/whatsapp/connect-byowaba # Initiate Gupshup embedded signup
POST /v1/dealer/whatsapp/save-byowaba    # Store BYOWABA credentials after signup
POST /v1/dealer/whatsapp/disconnect      # Revert to Agrodesk default
POST /v1/dealer/whatsapp/test            # Send test message to owner's phone

# Webhook
POST /v1/webhooks/gupshup               # Inbound messages + delivery reports
```

### 7.6 Migration from CloudApiProvider

```
Current:  CloudApiProvider (packages/channels/whatsapp/)
  └── Direct Meta Cloud API calls
  └── Single WABA (Agrodesk)
  └── Webhook signature verification via Meta

Migration:
  1. Create GupshupProvider implementing same WhatsAppProvider interface
  2. GupshupProvider wraps Gupshup API (which wraps Cloud API internally)
  3. Multi-tenant: resolve credentials per dealer_id
  4. Webhook: Gupshup webhook format → normalize to same internal event schema
  5. Keep CloudApiProvider as fallback (Agrodesk default can use either)
  6. Feature flag: gupshup_enabled per dealer for gradual rollout
```

### 7.7 Gupshup Pricing Impact

```
Per conversation (India, business-initiated):
  Meta fee:    ~₹0.47
  Gupshup fee: ~₹0.50
  Total:       ~₹0.97/conversation

Per conversation (user-initiated, 24h window):
  Meta fee:    ~₹0.35
  Gupshup fee: ~₹0.50
  Total:       ~₹0.85/conversation

BYOWABA mode:
  Dealer pays Gupshup directly — Agrodesk has no WA cost for that dealer.
  Agrodesk only pays for Agrodesk-default-number conversations.
```

---

## 8. Voice Infrastructure (Pipecat + Plivo + Sarvam)

### 7.1 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Call Dispatcher                        │
│  Celery task / manual trigger from PWA                  │
│  → checks: consent_call, business hours, cool-off,      │
│    plan limit, DND (Plivo scrubs)                       │
│  → initiates outbound call via Plivo API                │
└──────────────────────┬──────────────────────────────────┘
                       │ SIP
┌──────────────────────▼──────────────────────────────────┐
│                 Pipecat Pipeline                         │
│                                                          │
│  ┌────────┐  ┌──────┐  ┌──────┐  ┌──────┐  ┌────────┐ │
│  │ Plivo  │→ │ VAD  │→ │Sarvam│→ │Claude│→ │Sarvam  │ │
│  │Transp. │  │      │  │ STT  │  │ LLM  │  │Bulbul  │ │
│  │(SIP)   │← │      │← │      │← │      │← │ TTS    │ │
│  └────────┘  └──────┘  └──────┘  └──────┘  └────────┘ │
│                           │                              │
│              ┌────────────┴────────────┐                │
│              ▼            ▼            ▼                │
│          Mitra       Recovery      Service              │
│         (sales)       (dues)      (support)             │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
              Call Result → DB
              (outcome, transcript, recording_url, cost)
```

### 7.2 New Tables

```sql
-- Dealer telephony config
ALTER TABLE dealers ADD COLUMN
  plivo_auth_id VARCHAR(100),
  plivo_auth_token VARCHAR(200),    -- encrypted at rest
  plivo_phone_number VARCHAR(20),
  voice_enabled BOOLEAN DEFAULT FALSE;

-- Call logs
CREATE TABLE call_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_id UUID NOT NULL REFERENCES dealers(id) ON DELETE CASCADE,
    task_id UUID REFERENCES tasks(id) ON DELETE SET NULL,
    customer_id UUID NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    agent_type VARCHAR(30) NOT NULL,         -- mitra|recovery|service
    direction VARCHAR(10) NOT NULL DEFAULT 'outbound',
    phone VARCHAR(20) NOT NULL,
    plivo_call_uuid VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'initiated',  -- initiated|ringing|answered|completed|failed|no_answer
    outcome VARCHAR(30),                     -- interested|callback|promised_to_pay|confirmed|not_reachable|refused|...
    outcome_data JSONB DEFAULT '{}',         -- {promised_date, amount, ...}
    transcript TEXT,
    recording_url VARCHAR(500),
    duration_sec INTEGER,
    cost_paise INTEGER,                      -- Plivo + Sarvam cost
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX idx_call_logs_dealer ON call_logs(dealer_id, created_at DESC);
```

---

## 9. Folder Structure

### 8.1 Current + New (organized by domain)

```
agrodesk/
├── apps/
│   ├── api/                          # FastAPI backend (existing)
│   │   ├── app/
│   │   │   ├── agents/               # NEW: Voice agent brains
│   │   │   │   ├── voice_mitra.py
│   │   │   │   ├── voice_recovery.py
│   │   │   │   └── voice_service.py
│   │   │   ├── core/                 # Shared infra (existing)
│   │   │   │   ├── config.py
│   │   │   │   ├── media.py
│   │   │   │   ├── pubsub.py
│   │   │   │   └── usage.py          # NEW: Usage tracking + limit enforcement
│   │   │   ├── deps/                 # FastAPI dependencies (existing)
│   │   │   ├── middleware/           # NEW
│   │   │   │   └── usage_limiter.py  # Plan limit middleware
│   │   │   ├── models/              # SQLAlchemy models (existing + new)
│   │   │   │   ├── plan.py           # NEW
│   │   │   │   ├── subscription.py   # NEW
│   │   │   │   ├── usage.py          # NEW
│   │   │   │   ├── call_log.py       # NEW
│   │   │   │   ├── agent_config.py   # NEW
│   │   │   │   └── ... (existing)
│   │   │   ├── routers/             # API routes (existing + new)
│   │   │   │   ├── onboarding.py     # NEW
│   │   │   │   ├── subscription.py   # NEW
│   │   │   │   ├── voice.py          # NEW
│   │   │   │   ├── agent_config.py   # NEW
│   │   │   │   └── ... (existing)
│   │   │   ├── schemas/             # Pydantic schemas (existing + new)
│   │   │   ├── services/            # Business logic (existing + new)
│   │   │   │   ├── onboarding_service.py  # NEW
│   │   │   │   ├── subscription_service.py # NEW
│   │   │   │   ├── usage_service.py       # NEW
│   │   │   │   ├── call_service.py        # NEW
│   │   │   │   └── ... (existing)
│   │   │   └── security/            # Auth/JWT (existing)
│   │   ├── alembic/                 # Migrations (existing)
│   │   └── tests/                   # Tests (existing)
│   │
│   └── web/                         # Next.js PWA (existing)
│       └── src/
│           ├── app/
│           │   ├── (app)/           # Dealer side (existing)
│           │   │   ├── settings/
│           │   │   │   ├── agents/   # NEW: Agent config UI
│           │   │   │   ├── billing/  # NEW: Subscription UI
│           │   │   │   └── ... (existing)
│           │   │   ├── onboarding/   # NEW: Dealer onboarding wizard
│           │   │   ├── calls/        # NEW: Call logs
│           │   │   └── ... (existing)
│           │   ├── (farm)/          # Farmer side (existing)
│           │   └── (public)/        # Public pages (existing)
│           ├── components/
│           │   ├── onboarding/       # NEW: Wizard steps
│           │   ├── billing/          # NEW: Plan cards, usage bars
│           │   └── ... (existing)
│           └── messages/            # i18n (existing, extended)
│
├── packages/
│   ├── channels/                    # WhatsApp (Gupshup BSP) / SMS providers
│   ├── llm/                         # LLM providers (existing)
│   └── voice/                       # NEW: Pipecat voice infrastructure
│       ├── __init__.py
│       ├── pipeline.py              # Base Pipecat pipeline
│       ├── transports/
│       │   └── plivo.py             # Plivo SIP transport for Pipecat
│       ├── providers/
│       │   ├── sarvam_stt.py        # Sarvam STT adapter
│       │   └── sarvam_tts.py        # Sarvam Bulbul TTS adapter
│       └── config.py
│
├── docs/
│   ├── SYSTEM_DESIGN.md             # v1 (existing)
│   ├── SYSTEM_DESIGN_v2.md          # v2 (existing)
│   ├── SYSTEM_DESIGN_v3_SAAS.md     # THIS DOCUMENT
│   └── PROGRESS.md                  # Build tracker (existing)
│
├── infra/
│   ├── postgres/                    # DB init scripts (existing)
│   └── docker-compose.yml           # (existing)
│
├── scripts/
│   ├── load_lgd.py                  # LGD importer (existing)
│   └── seed_plans.py                # NEW: Seed default plans
│
└── datasets/                        # NEW: Training/eval data
    ├── voice_eval/                  # Voice agent evaluation sets
    │   ├── mitra_calls.jsonl
    │   ├── recovery_calls.jsonl
    │   └── service_calls.jsonl
    └── kb_templates/                # Brand-specific KB templates
        ├── mahindra/
        ├── tafe/
        └── swaraj/
```

---

## 10. Scale & Cost Considerations

### 9.1 Cost Per Dealer (Estimated)

```
Free tier dealer (20 leads/mo, no AI):
  Infra share: ~₹50/mo (DB + Redis + server share)
  WhatsApp: ~₹100/mo (100 msgs × ~₹1/conversation via Gupshup)
  Total: ~₹150/mo (we absorb this)

Pro dealer (500 leads/mo, all 3 agents + voice):
  Infra share: ~₹200/mo
  WhatsApp: ~₹5,000/mo (5000 msgs × ~₹1/conversation via Gupshup)
  AI (Claude): ~₹1,000/mo (200 agent calls × ~₹5 avg)
  Voice (Plivo + Sarvam): ~₹500/mo (100 calls × 3 min × ₹1.5/min)
  Total: ~₹6,700/mo → at ₹2,999/mo = negative (WA costs pass-through to dealer)
  Note: WA costs above plan limit billed to dealer or via Gupshup BYOWABA

Enterprise dealer (unlimited, all agents):
  Infra: ~₹500/mo
  WhatsApp: ~₹20,000/mo (dealer's own WABA — dealer pays Gupshup directly)
  AI: ~₹3,000/mo
  Voice: ~₹2,500/mo
  Total: ~₹8,000/mo → at ₹7,999/mo = break-even
  → Profit from: annual discount, usage overage fees, referrals
```

### 9.2 When to Scale

```
< 50 dealers:   Single server + managed Postgres (Supabase/Neon) + Upstash Redis
50-200 dealers:  Dedicated Postgres (RDS), Redis cluster, 2 API replicas
200-500 dealers: Read replicas, pgvector → dedicated vector DB, CDN for media
500+ dealers:    Sharding by region (Maharashtra, Punjab, etc.), dedicated voice servers
```

---

## 11. Trade-Off Analysis

| Decision | Chosen | Alternative | Why |
|---|---|---|---|
| Usage tracking in Redis + PG | Write-through Redis, nightly flush to PG | Pure PG counters | Redis = fast reads for limit checks; PG = durable billing record |
| JSONB for plan limits | JSONB on plans table | Separate columns per limit | Flexible — add new limits without migration. Tradeoff: no DB-level CHECK |
| Feature gates in code | Hardcoded map in middleware | Feature flag service (LaunchDarkly) | Simple, no external dependency. Revisit at 100+ dealers |
| Razorpay for billing | Razorpay Subscriptions | Stripe / Cashfree | Indian-first, INR native, UPI support, GST invoicing built-in |
| Manual admin review for onboarding | Admin approves each dealer | Auto-approve | Quality control at pilot scale. Auto-approve after trust signals |
| Free tier with hard limits | Pause on limit | Degrade quality (slower, less AI) | Simpler to implement. Clear upgrade signal. |
| Farmer free forever (v1) | No farmer monetization | Freemium farmer features | Farmer = lead source for dealers. Monetize via dealer subscription. |
| Per-dealer agent config in DB | JSONB / structured table | Config files / YAML | DB = editable from PWA. No deploy needed to change agent behavior. |
| Gupshup BSP for WhatsApp | Gupshup Partner API | Cloud API direct / other BSP | Programmatic dealer onboarding (BYOWABA), fast template approval, SMS fallback. Tradeoff: ~₹0.50/msg markup. Worth it for onboarding speed. |

---

## 12. Migration Path from Current State

### What exists → What to add

```
Existing (built, tested):
  ✓ RLS multi-tenancy
  ✓ Account + profile auth (staff + farmer)
  ✓ Dealer + User + Customer models
  ✓ Full lead/service/dues/stock/inbox/KB pipeline
  ✓ WhatsApp Cloud API provider (migrate to Gupshup BSP)
  ✓ Mitra agent (LangGraph)
  ✓ Farmer foundation + community + rentals + trust
  ✓ Owner dashboard + daily brief
  ✓ 21 migrations, 200+ tests

New for SaaS (build in order):
  1. plans + subscriptions + usage tables (migration 0022)
  2. dealer_agent_config table (migration 0023)
  3. Onboarding wizard (extend dealer creation)
  4. Gupshup BSP integration (GupshupProvider + BYOWABA flow)
  5. Usage tracking middleware + Redis counters
  6. Plan limit enforcement on existing endpoints
  7. Billing integration (Razorpay webhooks)
  8. Agent config UI (/settings/agents)
  9. WhatsApp settings UI (/settings/whatsapp) — BYOWABA embedded signup
  10. Subscription UI (/settings/billing)
  11. Farmer usage counters
  12. Voice infrastructure (packages/voice/)
  13. Call service + voice agent brains
  14. Call logs UI
  15. Admin: onboarding review, subscription management
```

---

## 13. All-India Location Coverage

### 12.1 Scope

Agrodesk is **all-India**, not Nashik-only. Nashik/Maharashtra is the pilot zone
(highest priority for tehsil neighbours curation, KB templates, and local language).

### 12.2 LGD Dataset (Oct 2026)

Source: `Dataset/India State,District and Villages/list-of-states-districts-sub-districts-and-villages-along-with-their-lgd-codes-as-of-12-oct-2026.xlsx`

```
35 states/UTs
781 districts
7,081 sub-districts (tehsils/talukas/mandals/blocks)
677,673 villages
```

Headers: `state_code, state_name, district_code, district_name, sub-district_code, sub-district_name, village_code, village_name`

All English names only — no local-language names in this dataset.

### 12.3 Existing Infrastructure (already built)

```
Models:  State, District, Tehsil, Village, TehsilNeighbour, DealerServiceArea
         ├── PK = LGD code (not auto-increment)
         ├── name_en + names JSONB (multi-language: en/hi/mr/ta/...)
         └── Hierarchy: State → District → Tehsil → Village

Import:  location_import.py
         ├── parse_rows() — flexible CSV column matching (handles LGD header variants)
         ├── import_level() — idempotent upsert in batches of 1000
         ├── import_neighbours() — bidirectional edge storage
         └── Admin API: POST /v1/admin/locations/import/{level}

CLI:     scripts/load_lgd.py — bulk load a directory of CSVs
         scripts/excel_to_lgd_csvs.py — NEW: convert Excel → 4 CSVs for load_lgd

Routing: routing_service.py
         ├── Dealer sets service areas (tehsils) via /v1/dealer/service-areas
         ├── Farmer picks location (state → district → tehsil → village) at onboarding
         ├── Lead routing: farmer's tehsil → nearby dealers (home tehsil first, then neighbours)
         └── Same-district fallback when no tehsil_neighbours curated
```

### 12.4 Loading the All-India Data

```bash
# Step 1: Convert Excel to CSVs
python -m scripts.excel_to_lgd_csvs \
  "Dataset/India State,District and Villages/list-of-...-2026.xlsx" \
  data/lgd/

# Step 2: Load into Postgres (top-down: states → districts → tehsils → villages)
python -m scripts.load_lgd data/lgd/

# This creates:
#   35 states
#   781 districts
#   7,081 tehsils
#   ~677k villages (takes a few minutes in batches of 1000)
```

### 12.5 Prioritization Strategy

```
Tier 1 — Pilot (day 1):
  ├── Maharashtra (Nashik, Ahmednagar, Pune — tractor belt)
  ├── Full tehsil_neighbours curated for pilot districts
  ├── KB templates: Mahindra, TAFE (Massey Ferguson), Swaraj
  └── Languages: en, mr, hi

Tier 2 — Expansion (month 2-3):
  ├── Punjab, Haryana, MP, Rajasthan, Gujarat (high tractor density)
  ├── Tehsil neighbours curated per new state
  ├── KB templates: Sonalika, John Deere, New Holland
  └── Languages: + pa, gu

Tier 3 — All India (month 4+):
  ├── AP, Telangana, Tamil Nadu, Karnataka, UP, Bihar
  ├── Same-district fallback for uncurated regions
  ├── Community-contributed neighbours (dealer/admin can suggest)
  └── Languages: + te, ta, kn, bn, or

All 677k villages are loaded from day 1 — only tehsil neighbours
and local-language names are progressively curated per region.
```

### 12.6 Local Language Names

The LGD Excel has English names only. Local-language names are added by:

1. **LGD website** — separate "Name in Local Language" column in state-wise downloads
2. **Census data** — has Hindi names for most entities
3. **Admin UI** — `POST /v1/admin/locations/import/{level}` with `--local-lang` flag
4. **Progressive** — `names` JSONB on each row merges on upsert, so importing
   Hindi names later doesn't overwrite existing Marathi names

```python
# Example: location row after importing English + Marathi
{
    "id": 5116,  # Niphad tehsil
    "name_en": "Niphad",
    "names": {"mr": "निफाड", "hi": "निफाड", "local": "निफाड"}
}
# name_in("mr") → "निफाड", name_in("ta") → "Niphad" (falls back to English)
```

---

## 14. Open Questions

1. **Trial period for Pro?** Currently no trial. Consider 14-day Pro trial for new signups?
2. **Overage billing?** When Pro dealer exceeds WA/voice limits, block or charge per-unit?
3. **Multi-location dealers?** Enterprise dealer with 3 showrooms = 1 workspace or 3?
4. **White-label?** Mahindra corporate wants all their dealers on Agrodesk with Mahindra branding?
5. **Farmer premium tier?** When/if farmers pay — premium stock alerts, priority routing?
6. **Data portability?** Dealer churns — can they export their data? Legal requirement under DPDP?
7. **Tehsil neighbour curation at scale?** Manual CSV per district doesn't scale to 781 districts. Options: community-sourced, geographic distance algo, or partner with LGD/NIC for adjacency data.

---

*End of document. This is a living design — update as decisions are made.*
