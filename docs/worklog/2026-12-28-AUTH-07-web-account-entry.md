# AUTH-07 web account entry

- **Date:** 2026-12-28
- **Who:** Codex
- **Branch / PR:** auth-07-web-account-flows
- **Status:** partly done

## What was done

Added localized /login and /signup pages with role selection, phone verification, retry and wrong-profile handling.

## Files changed (main ones)

apps/web/src/app/(auth), components/account/entry.tsx and frame.tsx. Browser coverage in apps/web/e2e/account.spec.ts.

## Decisions made

See docs/DECISIONS.md for the OTP transition and pending dealership access.

## Tests run and results

- Playwright on Edge passed 14/14 across account, landing and appearance specs, including 360×800 mobile and English, Hindi and Marathi. Browser tests stub OTP and sample API data.
- Web lint exited 0 with existing warnings and the local ESLint config. Typecheck and production build passed in a tracked web snapshot. Local recovery files still produce six type errors (DWEB-12).
- Ruff and scoped mypy passed. Pytest passed 14/14 for web registration, farmer and OTP using disposable PostgreSQL 16 with pgvector, including cross-account isolation and approval tests.

## Left to do / follow-ups

Connect Clerk middleware, Google, email and live SMS after provider setup.

## Notes for the next person or agent

REPO-15 blocks normal fresh database upgrades. For tests only, the temporary Alembic copy used a unique identifier for the support-case revision and upgraded both heads. No repository migration or shared database was changed.
