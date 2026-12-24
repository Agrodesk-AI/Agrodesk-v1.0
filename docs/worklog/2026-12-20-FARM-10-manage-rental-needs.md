# FARM-10 — Manage open rental needs

- **Date** 2026-12-20
- **Who** Codex
- **Branch** `codex/farm-10-rental-community-followups`
- **Status** verified locally

Farmers see their open rental needs alongside the rental browse controls. A successful cancellation removes the need from the list, and a failed cancellation leaves the action available to retry. Posting a new need refreshes the list. The page uses the existing farmer-owned list and cancellation APIs.

Playwright covered cancellation recovery at 360 × 800 in English, Hindi and Marathi and passed the existing rental listing and booking regression. The combined farmer rental and screen-state suite passed all 11 tests. TypeScript and scoped Next.js ESLint passed.
