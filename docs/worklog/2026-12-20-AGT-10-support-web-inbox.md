# AGT-10: Customer support web chat and dealer inbox handoff UI

- **Date:** 2026-12-20
- **Who:** OpenCode
- **Branch / PR:** sprint/agt-support-recovery / pending
- **Status:** done

## What was done

- Farmer support screen at `/farm/support` (linked from the farmer bottom nav and a
  home-screen bar): dealer picker when the farmer's phone is a customer at more than one
  dealer, new-request form (auto/explicit category, subject, description, optional linked
  service job), immediate acknowledgement card with the case number, case list and case
  timeline with customer message composer, own service job statuses (no amounts) and
  parts availability search (no prices).
- Dealer support inbox at `/support` (owner/sales/service, sidebar item plus mobile
  entry points on Today and Inbox): summary counters, view chips (open/unassigned/mine/
  all), case rows with status, priority, category, needs-staff and assignee badges.
- Dealer case screen at `/support/[caseId]`: customer details, linked service job,
  take-over, owner-only assignment to active support staff, status transition buttons,
  timeline with status transition text, and idempotent reply composer (one client key
  per send attempt, retained across network retries).
- Added `en`, `hi`, `mr` catalog entries for all new UI text (`support.*`, `nav.support`,
  `farmNav.support`) and shared `src/lib/support.ts` types/helpers mirroring the API.

## Files changed (main ones)

- `apps/web/src/app/farm/support/page.tsx`
- `apps/web/src/app/(app)/support/page.tsx`
- `apps/web/src/app/(app)/support/[caseId]/page.tsx`
- `apps/web/src/lib/support.ts`
- `apps/web/src/app/farm/layout.tsx`, `apps/web/src/app/farm/page.tsx`
- `apps/web/src/app/(app)/layout.tsx`, `apps/web/src/app/(app)/inbox/page.tsx`, `apps/web/src/app/(app)/today/page.tsx`
- `apps/web/src/messages/en.json`, `hi.json`, `mr.json`

## Decisions made

- Support inbox is a sidebar item (`secondary: true`) so the dealer mobile bottom bar
  keeps its existing 6 items within 360 px; mobile staff reach it from the Today and
  Inbox headers instead of overflowing the bottom bar.
- Farmer acknowledgement and timeline are rendered from API data only; the UI never
  shows prices or amounts on support screens.

## Tests run and results

```
cd apps/web && npm run typecheck
tsc --noEmit: no errors
```

## Left to do / follow-ups

- Browser verification at 360×800 and desktop in en/hi/mr is tracked under AGT-13.

## Notes for the next person or agent

- All controls on dealer screens inherit the 48 px mobile target rules from
  `globals.css`; keep new buttons/inputs/links inside `main`/`nav` so the rule applies.
