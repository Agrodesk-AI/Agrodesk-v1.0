# DWEB-15 responsive dashboards

- **Date** 2026-12-28
- **Who** Codex
- **Branch / PR** dweb-15-dashboards
- **Status** partly done

## What was done

- Added a Kisan Mitra banner, separate Talk and Chat entry points and four localized shortcuts. Kept enquiries, account warnings, support and nearby tehsils.
- Moved dealer financial summaries and urgent links ahead of reports on phones. Included overdue follow-ups in the attention list. Kept existing lead, staff and morning brief features.

## Files changed (main ones)

- Farmer layout, home and chat under apps/web/src/app/farm
- Dealer dashboard under apps/web/src/app/(app)/dashboard
- English, Hindi and Marathi messages and e2e/dashboards.spec.ts

## Decisions made

- Use existing stock and dues summaries with explicit scopes. Use a second microphone tap in chat to start voice input. See DECISIONS.md.

## Tests run and results

- npm run lint passed with existing unused-variable warnings outside these screens.
- npm run typecheck reported six existing DWEB-12 errors in recovery-mobile.spec.ts and recovery/recommendations/page.tsx. No dashboard errors.
- git diff --check passed.
- Playwright in Chrome, dashboards.spec.ts and farmer-catalogue.spec.ts, 9 passed in 22.7 seconds. The shared dev server reloaded during earlier attempts. The final run used an isolated warmed Next.js preview with matching source hashes. Checked 360×800, 768×800 and 1366×800 in English, Hindi and Marathi with light and dark system preferences.

## Left to do / follow-ups

- DWEB-15 still needs illustrated shortcuts, AI team activity and human review. DWEB-16 and DWEB-17 cover selling, nearby listings and consolidated filtered reports.

## Notes for the next person or agent

- Browser tests use synthetic responses. Do not infer total tractor revenue from won leads or total dues from tractor balances alone.
