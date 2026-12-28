# Agrodesk web design guide

Agrodesk helps farmers across India find suitable tractors and reach local dealers. Dealerships use it to manage enquiries, staff, stock, sales and follow-ups. A farmer should be able to start by speaking or tapping a picture. A dealer should be able to spot the next task at a glance.

This is the shared design target for responsive web. The images are concept previews with sample data. Check the [roadmap](docs/ROADMAP.md) and current routes before relying on a feature. Follow [AGENTS.md](AGENTS.md) and [architecture decisions](docs/DECISIONS.md) for implementation rules. The native Android experience has a separate design track.

[Dealer dashboard](#dealer-dashboard) · [Farmer dashboard](#farmer-dashboard) · [Entry and setup](#entry-and-setup) · [Design system](#design-system) · [Implementation handoff](#implementation-handoff)

## Dealer dashboard

![Owner dashboard with tractor filters, sales, collections, outstanding balance, lead stages, urgent work and compact AI team updates](docs/design/dealer-dashboard.png)

The owner starts with business performance and decisions. Let them filter by **All tractors**, **New** or **Used**. Keep the selected filter when opening the underlying records. On narrow screens, stack the totals and put **Needs attention** ahead of charts. Each alert opens the relevant lead, request or stock item.

| Metric | Meaning |
| --- | --- |
| Sales | Full value of completed tractor sales in the selected period. A won lead alone does not establish a sale. |
| Collections | Payments received during that period, including payments on older sales. Count each receipt once. |
| Outstanding today | Open tractor balances across periods, dated as of today. Show overdue amounts as a subset. |

For a ₹6 lakh March sale with ₹2 lakh received immediately and ₹4 lakh in April, March sales are ₹6 lakh. March collections are ₹2 lakh and April collections are ₹4 lakh. The balance reaches zero after the April receipt. Group dates in India time and format money for the selected Indian locale.

### Inventory

Use separate New and Used views under Stock. Record each new tractor on arrival with a stable ID, brand, model, chassis number, engine number, purchase details, availability and history. Keep identifiers as text. Derive quantities from units. Reserve, release or sell only the selected unit. Keep identifiers and purchase costs off public listings. Used stock retains its condition, hours, photos and own sales history.

Test with three identical models. Reserve one and sell another. One stays available. Releasing the reservation makes two available. Reject duplicate chassis entries within a dealership and prevent concurrent sales of one tractor. Reconcile amounts across both stock types without counting services or implements.

### People and AI employees

| Role | Starting point and scope |
| --- | --- |
| Owner | Full dealership dashboard, membership, confidential reports, billing and settings |
| Manager | Sales, revenue, team performance, inventory and operations. Keep profit margins, sensitive financial reports and billing owner-only. |
| Sales | Today, assigned leads, conversations, follow-ups and relevant stock |
| Recovery | Today, authorized balances and collection tasks |
| Service | Today, service jobs and maintenance tasks |

Show compact updates on the dashboard. The dedicated **AI Team** page uses the [Stitch project](https://stitch.google.com/projects/14333243281473231187) as the reference for profiles and character identity. **Riva** handles leads, **Neel** prepares owner reports, **Kabir** matches used tractors to buyers, **Naira** handles support handoffs and **Mira** drafts payment reminders for staff. Use these AGT-15 names even where older dashboard previews show legacy names. Clearly identify each as an AI assistant. Only show assistants and actions available to the signed-in role.

Open a contextual panel beside a lead, stock item or report. On phones, keep the selected record visible above it. Preserve the draft, filters, scroll position and keyboard focus when returning from a full profile. Apply access checks to server queries, generated summaries and actions as well as navigation.

**Handoff example.** When a farmer asks for a discount, Riva pauses and assigns one handoff to the responsible employee. Escalate to the manager after the configured interval if nobody takes over. Taking over stops escalation. Remind that employee if the farmer is still waiting. A failed send must remain actionable. The suggested owner fallback and business-hours timer still need confirmation.

Routine follow-ups require recorded consent. Honor opt-outs immediately. Route pricing, discounts, delivery commitments, finance, subsidies, complaints and uncertain answers to a human. Never let an approval bypass agent guardrails.

## Farmer dashboard

![Farmer web home on desktop and phone with Kisan Mitra, Talk and Chat, four illustrated actions and nearby tractor listings](docs/design/farmer-dashboard.png)

Keep **Kisan Mitra** visible with a short greeting, 3D portrait and distinct **Talk** and **Chat** actions. On phones use a compact banner. At 360 × 800 aim to keep both actions and the first shortcut row visible at default text size. Ask for microphone permission only after Talk. If access fails, explain how to continue with Chat.

Use four labeled shortcuts for finding a tractor, selling a tractor, renting equipment and locating dealers. Show one row on wide screens and two columns on phones. Start with nearby options. Personalize as the farmer shares crops, land size or equipment needs. Where there are no nearby matches, offer a wider search or a location change.

## Entry and setup

1. **Public home.** Use an Indian farm at sunrise and scroll-driven storytelling. Provide language, appearance, sign-in and Dashboard access. Make **Proceed as a farmer** and **Proceed as a dealer** available immediately. The role links open separate landing pages.
2. **Role pages.** Combine animated showcases with optional guided conversations. Use localized scripted choices and sample data. Demonstrate Kisan Mitra helping with tractor selection or the dealer team working an enquiry. Keep registration, replay and skip accessible. Demos never contact customers.
3. **Authentication.** Treat the public role as a preference. Confirm the role once after first sign-in. Returning users enter their saved workspace. If the choice conflicts, offer the correct workspace or account switching. Invited staff join the existing dealership and skip role selection. Preserve the invitation through login and handle expired or reused links.
4. **Farmer setup.** Collect name, language, verified mobile and location through tehsil. Village is optional. Preserve the existing age check. Ask about farming details later when useful. Keep contact consent separate.
5. **Dealer setup.** Collect owner and business details and select authorized brands from a searchable catalog. Request registration proof, GST certificate where applicable and a manufacturer authorization letter per brand. Save progress and support replacing a rejected file individually.

### Dealer activation

During review, owners can configure the workspace, prepare private drafts and invite employees. Staff share the pending restrictions. Only **business hours** and **service areas** count toward the setup checklist. Show verification separately. Invitations, branding and personalization are optional.

Require verified business, completed setup and approval for the specific brand before going live. One pending brand must not block an approved one. Enforce the checks on listings, enquiries and AI actions. For general enquiries require at least one approved brand and apply location and capacity rules. Recommend approved brands only.

## Design system

| Concern | Working rule |
| --- | --- |
| Visual hierarchy | Warm photography and an editorial headline for public pages. Use clear sans-serif controls, purposeful illustrations and concise verb-led labels. Keep workspaces calm and easy to scan. |
| Theme | System by default, following device changes. Remember explicit Light or Dark until System is selected. Both previews represent theme examples. Both roles support every mode. |
| Color and type | Use BoardUI semantic tokens and composite typography from AGENTS.md. Define green accents centrally. Use labeled charts and pair status color with text or an icon. |
| Layout | Start with 16 px phone gutters, 24 px tablet and 32 px desktop. Adapt to available space, translated text and zoom. Use 48 px touch targets, logical spacing and visible focus. |
| Language | English, Hindi and Marathi from catalogs. Test Devanagari line height, wrapping, dates and amounts. Keep locations, brands and languages data-driven. |
| Motion | Keep ordinary scrolling and keyboard navigation. Load the hero poster and role links first. Provide static content for reduced motion. Animate characters in response to actual activity. |
| Failures | Design loading, first-use, empty, stale, offline, expired-session, denied and retry states. Distinguish unavailable values from zero. Keep valid inputs after errors and avoid duplicate submissions. |

Use BoardUI first. Check installed components before adding any. Use the repository’s direction, class-merging, form and scroll-fade conventions. Treat shadcn, React Bits, Framer and the other shortlisted libraries as candidates for specific gaps. Review compatibility and bundle cost before adding dependencies.

## Implementation handoff

The [planning brief](https://chatgpt.com/space/page_6fd9b62bf7d881918c78dbad4844eb65) contains supporting mockups and a Riva navigation prototype. The following sequence reflects the repository at the DWEB-10 handoff. Verify the target branch before starting.

| Order | Existing entry point | Work to coordinate |
| --- | --- | --- |
| 1. Foundation | [Web dependencies](apps/web/package.json), [web CSS](apps/web/src/app/globals.css) | DWEB-11 integrates Tailwind 4, [BoardUI tokens](apps/web/src/styles/theme.css), direction, appearance and sheet scrolling. Use the web app’s own styles and components when migrating existing screens. |
| 2. Public pages | [Public pages](apps/web/src/components/landing) | DWEB-13 adds /, /farmers and /dealers. Use Higgsfield for generated images and video. The guided conversations are local examples. Role registration still depends on the account flow. |
| 3. Identity | [Phone login](apps/web/src/app/(auth)/login/page.tsx), [session routing](apps/web/src/lib/auth.ts) | The [account screens](apps/web/src/components/account) use phone OTP for /login and /signup. Public role links set a preference. Clerk, permanent role policy and invitation acceptance are pending. |
| 4. Farmer | [Onboarding](apps/web/src/app/onboarding/page.tsx), [farm home](apps/web/src/app/farm/page.tsx) | Name, date of birth, preferred language and LGD location are in the first two steps. Follow up on optional farm information, consent and voice support. |
| 5. Dealer | [Setup service](apps/api/app/services/onboarding_service.py), [routing](apps/api/app/services/routing_service.py) | Owner registration, business hours, tehsils and submission are implemented. During review, owners can add staff numbers for activation at approval. Manager, invitation acceptance, documents and independent brand checks remain open. |
| 6. Business | [Dashboard](apps/web/src/app/(app)/dashboard/page.tsx), [used stock](apps/api/app/services/stock_service.py) | Add new-unit stock, receipts and consolidated metrics. Confirm role permissions and test concurrent reservations and sales. |
| 7. AI team | [Inbox](apps/api/app/services/inbox_service.py) | Add dedicated profiles, contextual panels, scoped reports, timed escalation and post-takeover reminders. Test consent, handoff and agent evaluations. |
| 8. Release | [Web browser tests](apps/web/e2e) | Check each affected route at 360 × 800, tablet, desktop, landscape and 200% zoom. Test both themes, System changes, three languages, slow media, keyboard and reduced motion. |

### Working across agents

Claim a roadmap item and identify shared files before editing. Coordinate changes to the global theme, app shell, generated API client and catalogs. Keep dealership identity server-derived and test cross-tenant denial. A UI preview does not grant API permissions. Record changes, verification results and outstanding dependencies in the worklog. Update this guide when the agreed experience changes.
