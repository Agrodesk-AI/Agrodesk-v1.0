# Agrodesk — Page Reference for UI Design

> Every app page documented: route, role access, API endpoints, components, data shape, UI patterns.
> Feed this to Google Stitch for screen-accurate UI generation.

---

## App Shell — `(app)/layout.tsx`

**Nav structure:** Bottom bar (mobile, 5 slots) + 56px sidebar (desktop) with "Agrodesk" branding.

| Nav Key | Icon | Route | Roles |
|---------|------|-------|-------|
| dashboard | LayoutDashboard | /dashboard | owner |
| today | CalendarCheck | /today | all staff |
| leads | Users | /leads | owner, sales, platform_admin |
| inbox | MessageCircle | /inbox | owner, sales |
| add | Plus (FAB) | /leads/new | — |
| service | Wrench | /service | owner, service |
| dues | IndianRupee | /dues | owner, recovery |
| stock | Tractor | /stock | owner, sales |
| parts | Package | /parts | owner, service |
| settings | Settings | /settings | owner |
| profile | UserCircle | /profile | all |

**Inbox badge:** Polls `GET /v1/inbox/summary` every 60s → `needs_human` count.
**FAB:** Elevated circle button linking to `/leads/new`.
**Auth:** JWT decode, redirect to `/login` if expired. Staff-only area.

---

## 1. Dashboard — `/dashboard`

**Route:** `(app)/dashboard/page.tsx`
**Roles:** owner only
**API:** `GET /v1/dealer/dashboard` → `Dashboard`

### Sections (top → bottom)

1. **Stat tiles** — 2×2 grid (mobile) / 4-col (desktop)
   - `open_leads`, `new_today`, `overdue`, `won_mtd`
   - Each tile: label, big number, optional trend arrow

2. **Pipeline bar chart** — Horizontal bars per stage with counts
   - Stages: new → contacted → qualified → visit_planned → negotiation → won/lost

3. **Attention row** — Scrollable pill badges
   - `handoffs`, `jobs_ready`, `dues_overdue`, `aged_stock`, `stock_opens_24h`
   - Each links to respective page with filter

4. **Workshop / Dues / Stock card** — Links to `/service`, `/dues`, `/stock` with live counts

5. **Brief card** — Daily WhatsApp brief settings
   - Toggle enable/disable
   - Time picker (05:00–11:00 IST, 30min steps)
   - Preview button

6. **Guide card** — Agrodesk Guide leads with SLA deadlines

7. **Overdue leads card** — List of overdue leads

8. **Staff table** — Columns: name, role, open_leads, overdue, done_today/due_today

9. **Sources MTD** — Lead sources this month, bar or list

---

## 2. Today — `/today`

**Route:** `(app)/today/page.tsx`
**Roles:** all staff
**API:** `GET /v1/tasks/today` → `Task[]`

Each task loads its subject via separate API:
- `dues` → `GET /v1/dues/{id}`
- `service` → `GET /v1/service/jobs/{id}`
- `lead` → `GET /v1/leads/{id}`
- `handoff` → `GET /v1/leads/{id}` + `GET /v1/customers/{id}`

### Task card

| Field | Source |
|-------|--------|
| Icon | Wrench (service), IndianRupee (dues), Hand (handoff), Users (lead) |
| Title | customer name |
| Subtitle | model/kind + context |
| Badge | task type (follow_up, service_reminder, dues_followup, agent_handoff) |

**Actions per card:**
- "Mark outcome" → OutcomeSheet (bottom sheet)
- Phone call link (tel:)
- "Open chat" for handoffs → navigates to `/inbox/{customer_id}`

**Special:** Outcome "paid" on dues → redirects to `/dues/{due_id}`
**Empty state:** "Add Lead" button for owner/sales roles

---

## 3. Leads List — `/leads`

**Route:** `(app)/leads/page.tsx`
**Roles:** owner, sales, platform_admin
**API:** `GET /v1/leads?stage={stage}`

### UI

- **Stage filter chips:** all, new, contacted, qualified, visit_planned, negotiation, won, lost
- **Action buttons:** Import (top-right), Add (+)

### Lead card

| Element | Detail |
|---------|--------|
| Title | `model_interest` or "—" |
| Source badge | facebook, walk_in, referral, oem, other |
| Score badge | 🔥 hot (≥80), 🟡 warm (≥50) |
| Stage badge | colored by stage |
| Next action | relative date |
| Guide leads | "Respond by" text for agrodesk_guide source + new stage |

Links to `/leads/{id}`.

---

## 4. Lead Detail — `/leads/[id]`

**Route:** `(app)/leads/[id]/page.tsx`
**Roles:** owner, sales, platform_admin
**APIs:**
- `GET /v1/leads/{id}` → `Lead`
- `GET /v1/customers/{customer_id}` → `Customer`
- `GET /v1/leads/{id}/events` → `LeadEvent[]`

### Sections

1. **Header card** — Customer name, phone, stage badge
   - Model interest, source, next action date

2. **Chat link banner** — Links to `/inbox/{customer_id}`
   - If `needs_human`: accent border, Hand icon, "Mitra handed off"
   - Else: MessagesSquare icon, "WhatsApp chat"

3. **Stock matches** — `<LeadStockFits>` component (matching used stock)

4. **Timeline** — `<Timeline events={events}>` chronological event list

5. **Fixed bottom bar** (mobile) / inline buttons (desktop):
   - **Call** button (tel: link)
   - **WhatsApp** button (wa.me link)
   - **Move stage** button → `<TransitionSheet>` (stage change + notes)

---

## 5. New Lead — `/leads/new`

**Route:** `(app)/leads/new/page.tsx`
**Roles:** owner, sales
**API:** `POST /v1/leads` → `Lead`

### Form fields

| Field | Type | Required |
|-------|------|----------|
| Phone | numeric input, 10+ digits | ✅ |
| Name | text | ✅ |
| Model interest | text | — |
| HP | numeric (10–150) | — |
| Budget | numeric (Indian format) | — |
| Source | chip select: facebook, walk_in, referral, oem, other | default: walk_in |
| Next action | preset chips: today 6pm, tomorrow 10am, in 3 days, next week | default: first |

**On success:** redirect to `/leads/{id}`
**Offline:** QueuedError → redirect to `/leads`

---

## 6. Lead Import — `/leads/import`

**Route:** `(app)/leads/import/page.tsx`
**Roles:** owner, sales
**API:** `POST /v1/leads/import` (multipart form)

### 3-step wizard

**Step 1 — Upload**
- Drop zone for CSV / XLSX
- File picker (accept .csv, .xlsx, .xlsm)

**Step 2 — Map columns**
- Auto-detected CSV headers shown
- Canonical fields: phone, name, model_interest, source, campaign, ad_name, next_action_at
- Auto-match by common column names
- Default source: chip select (facebook, walk_in, referral, oem, other)
- Duplicate policy: skip / update_customer / create_lead_only (radio-style cards)
- Dry run checkbox (default: on)
- Required: phone + name mapped

**Step 3 — Results**
- Stats: total, created, updated, skipped, errors count
- Error list (first 10 shown, scrollable)
- Download errors CSV button
- If dry run: "Submit for real" button

---

## 7. Inbox List — `/inbox`

**Route:** `(app)/inbox/page.tsx`
**Roles:** owner, sales
**API:** `GET /v1/inbox?view={needs_human|all}` — polls every 30s

### UI

- **View filter chips:** "Needs human" / "All"

### Thread row

| Element | Detail |
|---------|--------|
| Customer name | bold |
| Last message | author prefix + text, truncated |
| Badges | "Human Owned" / "Mitra Owned", handoff_reason, opted_out, window_closed |

Links to `/inbox/{customerId}`.

---

## 8. Inbox Thread — `/inbox/[customerId]`

**Route:** `(app)/inbox/[customerId]/page.tsx`
**Roles:** owner, sales
**APIs:**
- `GET /v1/inbox/{customerId}` → `InboxThread`
- `POST /v1/inbox/{customerId}/reply` (send message)
- `POST /v1/inbox/{customerId}/take-over` (human takes control)
- `POST /v1/inbox/{customerId}/resume-agent` (hand back to Mitra)

Auto-polls every 15s. Auto-scrolls to bottom.

### Sections

1. **Header card**
   - Customer name, phone, call button, "Open lead" link
   - Owner state bar: Bot icon (Mitra owns) or Hand icon (you own)
   - Toggle button: "Take over" / "Resume Mitra"

2. **Message bubbles**
   - Customer messages: left-aligned, surface bg
   - Mitra (agent) messages: right-aligned, primary/10 bg
   - Staff messages: right-aligned, secondary/25 bg
   - System messages: right-aligned, muted bg
   - Each bubble: text, timestamp, author label
   - Failed messages: danger text with error
   - Agent runs: expandable `<RunNote>` with trace steps, intent, model, latency, tokens

3. **Composer bar** (fixed bottom on mobile)
   - If window closed or opted out: disabled state with explanation
   - If open: textarea (max 1000 chars) + send button
   - Window expiry time shown
   - Note: replying as staff auto-takes-over from agent

---

## 9. Service Board — `/service`

**Route:** `(app)/service/page.tsx`
**Roles:** owner, service
**API:** `GET /v1/service/jobs?view={active|delivered}`

### Views

**Active view — Kanban 3 columns:**
- `open` → `in_progress` → `ready`
- Each column scrollable

**Delivered view — 2-col grid**

### Job card

| Element | Detail |
|---------|--------|
| Job number | `#JOB-xxx` |
| Job type | paid_service, free_service, repair, warranty, breakdown |
| Customer name | — |
| Tractor model | — |
| Registration no | — |
| Complaint | truncated text |
| Assigned to | staff name |
| Promised at | date, red if late |

### New Job Sheet (bottom sheet)

| Field | Type |
|-------|------|
| Phone | numeric |
| Customer name | text |
| Tractor model | text |
| Registration no | text |
| Hour meter | numeric |
| Job type | chips: paid_service, free_service, repair, warranty, breakdown |
| Complaint | textarea |
| Estimate | numeric (₹) |

**API:** `POST /v1/service/jobs` → redirects to `/service/{id}`

---

## 10. Job Detail — `/service/[id]`

**Route:** `(app)/service/[id]/page.tsx`
**Roles:** owner, service
**APIs:**
- `GET /v1/service/jobs/{id}` → `ServiceJob`
- `POST /v1/service/jobs/{id}/transition` (status change)
- `POST /v1/service/jobs/{id}/share` (WhatsApp share)

### Status flow
```
open → in_progress → ready → delivered
                         ↘ in_progress (rework)
any open status → cancelled
```

### Sections

1. **Header** — Job no, type, tractor model, registration, status badge

2. **Customer card** — Name, phone, call button, complaint text, work done

3. **Details card** — Key-value rows:
   - Assigned, hour meter, promised date, estimate, final bill, paid, delivered date
   - Next service due, cancel reason, balance due (links to `/dues/{id}` for owner/recovery)

4. **Job lines** — `<JobLines>` component (parts + labor line items), editable if open

5. **Actions row:**
   - Print job card → `/service/{id}/card`
   - Share on WhatsApp

6. **Status buttons** — Based on current status (next transitions)

7. **Deliver sheet** — Complex bottom sheet:
   - Final bill (from lines or manual)
   - Paid now amount, balance auto-creates due
   - Hour meter reading
   - Next service: preset chips (30/90/180 days) or by-hours
   - Work done textarea

8. **Cancel sheet** — Reason input, confirm button

---

## 11. Job Card (Print) — `/service/[id]/card`

**Route:** `(app)/service/[id]/card/page.tsx`
**Roles:** owner, service
**API:** `GET /v1/service/jobs/{id}/card` → `JobCard`

Printable A4 / 80mm thermal receipt layout. White bg, black text.

### Sections
- **Header:** Dealer name, city, phone | Card title, job no, type, date
- **Customer/Tractor:** 2-col grid — name, phone | model, reg, hours
- **Complaint + Work done**
- **Line items table:** item, qty, unit price, amount (with kind: part/labour)
- **Totals:** Subtotal, discount, total, paid, balance
- **Next service reminder**
- **Signature lines:** Customer / Workshop
- **Footer:** "Not a tax invoice"

**Actions (hidden on print):** Download PDF, Print button

---

## 12. Stock List — `/stock`

**Route:** `(app)/stock/page.tsx`
**Roles:** owner, sales
**APIs:**
- `GET /v1/stock/summary` → summary stats
- `GET /v1/stock?view={open|sold|withdrawn}`

### Summary cards (top)
- Available count, Reserved count, Stock value (₹), Sold this month
- Aged warning banner if 90+ days items exist

### View filter chips: Open / Sold / Withdrawn

### Stock card

| Element | Detail |
|---------|--------|
| Photo | 4:3 aspect ratio, cover image |
| Match count badge | lead matches |
| Status badge | available (green), reserved (amber), sold (grey) |
| Brand + Model | title |
| Spec line | year · hours · HP |
| Asking price | ₹ formatted |
| Days in stock | count |

### Add Sheet

| Field | Type |
|-------|------|
| Kind | chips: tractor, implement |
| Brand | text |
| Model | text |
| Year | numeric |
| Hours | numeric |
| HP | numeric |
| Registration | text |
| Condition | chips: excellent, good, fair, needs_work |
| Asking price | numeric (₹) |
| Purchase price | numeric (₹) — owner only |

---

## 13. Stock Detail — `/stock/[id]`

**Route:** `(app)/stock/[id]/page.tsx`
**Roles:** owner, sales
**APIs:**
- `GET /v1/stock/{id}` → `StockItem`
- `POST /v1/stock/{id}/reserve`
- `POST /v1/stock/{id}/sell`
- `POST /v1/stock/{id}/withdraw`
- `POST /v1/stock/{id}/release`
- `PATCH /v1/stock/{id}` (edit price)
- `POST /v1/stock/{id}/photos` (upload)
- `POST /v1/stock/{id}/photos/{photoId}/cover`
- `DELETE /v1/stock/{id}/photos/{photoId}`

### Sections

1. **Photo gallery** — Main image (4:3) + thumbnail strip (max 8 photos)
   - Upload button, make cover, delete photo
   - Camera icon placeholder when no photos

2. **Header** — Kind, condition, brand+model, registration, price, status badge

3. **Details card** — Key-value rows:
   - Year, hours, HP, in stock since/days, asking price
   - Purchase price (owner only), margin calculation
   - Reserved for (name, phone, until date)
   - Sold to, sold date
   - Balance due link
   - Withdraw reason

4. **Action buttons** (varies by status):
   - Available: Sell, Reserve, Edit price, Withdraw
   - Reserved: Sell, Release, Edit price, Withdraw
   - Withdrawn: Relist
   - Sold: none

5. **Stock matches** — `<StockMatches>` component (matching leads)

6. **Reserve sheet** — Customer phone+name, hold-until date
7. **Sell sheet** — Customer phone+name, sold price, received amount, balance → auto-creates due
8. **Withdraw sheet** — Reason input
9. **Price edit sheet** — New asking price

---

## 14. Dues List — `/dues`

**Route:** `(app)/dues/page.tsx`
**Roles:** owner, recovery
**APIs:**
- `GET /v1/dues/summary` → summary stats
- `GET /v1/dues?status=open&bucket={filter}&mine={bool}`

### Summary row
- Outstanding (₹), Overdue (₹), Promised this week (₹), Collected this month (₹)

### Filters
- Bucket chips with counts + amounts (overdue buckets by days)
- "Mine" checkbox (assigned to me)

### Due row

| Element | Detail |
|---------|--------|
| Customer name | bold |
| Kind | tractor_balance, service_bill, parts, implement, other |
| Description | truncated |
| Bucket badge | colored by overdue severity |
| Days overdue | number |
| Promised on | date |
| Disputed | flag badge |
| Balance / Amount | ₹ formatted |
| Assigned to | staff name |

### New Due Sheet

| Field | Type |
|-------|------|
| Phone | numeric |
| Customer name | text |
| Kind | chips: tractor_balance, service_bill, parts, implement, other |
| Amount | numeric (₹) |
| Due on | date picker |
| Description | text |

---

## 15. Due Detail — `/dues/[id]`

**Route:** `(app)/dues/[id]/page.tsx`
**Roles:** owner, recovery
**APIs:**
- `GET /v1/dues/{id}` → `DueDetail`
- `POST /v1/dues/{id}/payments` (record payment)
- `POST /v1/dues/{id}/write-off` (owner only)

### Sections

1. **Header card**
   - Kind label, customer name, phone, call button
   - Description text
   - Balance (large ₹), "of {amount}" subtitle
   - Status badge (overdue days or due date)
   - Promised badge, Disputed badge
   - Assigned to, last contact date
   - Link to source service job if exists
   - Write-off reason if written off

2. **Action buttons** (if open):
   - Record payment
   - Write off (owner only)

3. **Payments list** — Chronological
   - Each: date, mode (cash/upi/cheque/bank/other), reference, recorded by, amount

4. **Payment sheet:**
   - Amount input + "Full" button (auto-fills balance)
   - Mode chips: cash, upi, cheque, bank, other
   - Reference input, received-on date picker

5. **Write-off sheet:**
   - Warning with balance amount
   - Reason input (min 3 chars)
   - Danger confirm button

---

## 16. Parts Inventory — `/parts`

**Route:** `(app)/parts/page.tsx`
**Roles:** owner, service
**API:** `GET /v1/parts?q={search}&low_stock={bool}`

### UI
- Search input (by part_no or description)
- "Low stock" filter chip with count badge

### Part card

| Element | Detail |
|---------|--------|
| Description | title |
| Part number | subtitle |
| Low stock badge | red, if qty ≤ min_qty |
| Qty on hand | number |
| Unit price | ₹ |

### Part Form Sheet (add/edit)

| Field | Type | Note |
|-------|------|------|
| Part number | text | — |
| Description | text | — |
| Unit price | numeric (₹) | — |
| Cost price | numeric (₹) | owner only |
| Qty on hand | numeric | add mode only |
| Min qty | numeric | low-stock threshold |

### Restock Sheet
- Shows current qty
- "Add qty" input → adds to on_hand

---

## 17. Profile — `/profile`

**Route:** `(app)/profile/page.tsx`
**Roles:** all staff
**API:** `GET /v1/me` → `Me`

### Sections

1. **User info** — Name, phone, role

2. **Language picker** — Chip select for available locales

3. **Quick links** (role-based):
   - Used Stock → `/stock` (owner, sales)
   - Dealer Settings → `/settings` (owner)

4. **Profile switcher** — `<ProfileSwitcher>` component (multi-dealer support)

5. **Sign out** — Single device
6. **Sign out all** — All devices (with confirmation dialog)

---

## 18. Settings — `/settings`

**Route:** `(app)/settings/page.tsx`
**Roles:** owner only (others see "Owner only" message)

### Tab navigation (chips): Team / Business / Areas / Activity

| Tab | Component | Purpose |
|-----|-----------|---------|
| Team | `<TeamSection>` | Staff management (invite, roles, remove) |
| Business | `<BusinessSection>` | Dealer profile, business hours, branding |
| Areas | `<AreasSection>` | Service area / territory management |
| Activity | `<ActivitySection>` | Audit log / activity feed |

---

## Design Tokens Reference

| Token | Value |
|-------|-------|
| bg | #0D0D0D |
| card/surface | #16213E / #1A1A2E |
| primary (lime) | #BEFF00 |
| text | white |
| muted | white/60% |
| border | white/10% |
| danger | red-500 |
| accent (amber) | amber-500 |

**Fonts:** Poppins (display), Inter (body), JetBrains Mono (data)
**Corner radius:** 12px (cards), full (chips/badges)
**Mobile-first:** 375px base, max-w-5xl desktop

## AI Agents

| Agent | Role | Color |
|-------|------|-------|
| Riva | Lead Agent — scores, drafts, escalates | Lime #BEFF00 |
| Munshi | Owner's Assistant — briefs, analytics | Amber |
| Dada | Sales Helper — stock matching, follow-ups | Blue |
