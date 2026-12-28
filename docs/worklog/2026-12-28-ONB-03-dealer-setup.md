# ONB-03 dealer setup

- **Date:** 2026-12-28
- **Who:** Codex
- **Branch / PR:** auth-07-web-account-flows
- **Status:** partly done

## What was done

Added owner registration, hours, service areas, review submission and staged staff activation. Verified account identity supplies the owner phone.

## Files changed (main ones)

apps/web/src/components/account/dealer.tsx, apps/api/app onboarding router, schema and services, tests/test_web_registration.py. Browser coverage in apps/web/e2e/account.spec.ts.

## Decisions made

See docs/DECISIONS.md for the OTP transition and pending dealership access.

## Tests run and results

- Playwright on Edge passed 14/14 across account, landing and appearance specs, including 360×800 mobile and English, Hindi and Marathi. Browser tests stub OTP and sample API data.
- Web lint exited 0 with existing warnings and the local ESLint config. Typecheck and production build passed in a tracked web snapshot. Local recovery files still produce six type errors (DWEB-12).
- Ruff and scoped mypy passed. Pytest passed 14/14 for web registration, farmer and OTP using disposable PostgreSQL 16 with pgvector, including cross-account isolation and approval tests.

## Left to do / follow-ups

Add invitation acceptance, Manager permissions, secure documents and independent brand activation.

## Notes for the next person or agent

REPO-15 blocks normal fresh database upgrades. For tests only, the temporary Alembic copy used a unique identifier for the support-case revision and upgraded both heads. No repository migration or shared database was changed.
