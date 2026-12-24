# FARM-11 — Keep community pagination in its category

- **Date** 2026-12-20
- **Who** Codex
- **Branch** `codex/farm-10-rental-community-followups`
- **Status** verified locally

The selected category owns its own feed state. Navigating to another category resets its pagination and leaves responses from the old feed with the old component. Category buttons expose their selected state to assistive technology.

Playwright reproduced the overlap by delaying page two of All, switching to Questions and loading page two there. The 360 × 800 combined suite passed all 11 tests, including community screen states in English, Hindi and Marathi. TypeScript and scoped Next.js ESLint passed.
