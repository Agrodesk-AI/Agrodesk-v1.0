# REPO-05 local demo sign-in

- **Date** 2026-12-28
- **Who** Codex
- **Branch / PR** repo-05-local-demo-logins (local)
- **Status** done

## What was done

- Repaired the demo seed, verified idempotence and exercised separate owner and farmer accounts through the login page. Owner opens Today and can select Dashboard. Farmer opens the farm home.
- Added a demo-only OTP factory override. Normal OTP requests continue to use the random generator. A missing staff user now gets a 401 during sign-out.

## Files changed (main ones)

- apps/api/scripts/seed_demo.py, app/routers/auth.py, app/services/auth_service.py
- apps/api/tests/test_demo_logins.py and apps/web/e2e/demo-login.spec.ts

## Decisions made

- See REPO-05 in DECISIONS.md. Use the existing isolated local database, fake SMS and synthetic location records. Keep codes out of version control.

## Tests run and results

- Seed ran twice against the same database without conflicts.
- Playwright demo-login.spec.ts in Chrome against port 3169 passed both tests in 15.6 seconds. Both rejected a swapped code before accepting the correct one.
- pytest tests/test_demo_logins.py passed 5 tests. Ruff and scoped mypy with explicit package bases passed for the four Python files. ESLint passed on the new web test.
- Web typecheck still reports the six unrelated DWEB-12 errors in recovery-mobile.spec.ts and recovery/recommendations/page.tsx.

## Left to do / follow-ups

- Human review. DWEB-12 remains separate.

## Notes for the next person or agent

From apps/api, set DATABASE_URL to the restricted local app role on agrodesk_local_web, REDIS_URL to local Redis, ENV=local, SMS_PROVIDER=fake and a fresh JWT_SECRET. Set distinct six-digit E2E_OWNER_FIXED_CODE and E2E_FARMER_FIXED_CODE in the process environment, then run python -m scripts.seed_demo. The current local database and Redis ports are 55487 and 55488. The launcher serves on loopback port 8000 by default. Run the browser smoke test with the same two environment variables and E2E_BASE_URL pointing to the local frontend. Each run uses one OTP request per account.
