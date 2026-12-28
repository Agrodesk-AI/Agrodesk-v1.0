# REPO-15: Repair duplicate Alembic revision 0032

- **Date:** 2026-12-29
- **Who:** Codex
- **Branch / PR:** repo-15-repair-migrations / #19
- **Status:** done, pending review

## What was done

- Kept the support schema at 0032 and moved farmer appeals to 0033.
- Made 0033 detect which schema exists and install what is missing.
- Added a local Windows setup guide for the web app, API, database and jobs.

## Files changed (main ones)

- `apps/api/alembic/versions/0033_farmer_appeals.py`
- `docs/runbooks/windows-local-setup.md`

## Decisions made

- Online upgrades handle both variants of the old 0032. A rollback to 0032
  restores the support-only schema.

## Tests run and results

- Alembic reports a single head, 0033.
- PostgreSQL 16 + pgvector: fresh, old support-only, and old appeals-only databases
  each passed upgrade, forced RLS checks, existing table identity preservation,
  downgrade to 0032, and re-upgrade to 0033.
- API lifespan and /health passed with a least-privileged database role.
- API Ruff lint, migration formatting and scoped mypy passed.
- 13 focused tests passed for farmer appeals, support, phone sign-in and tenant isolation.
- Full local API run: 363 passed, 1 skipped, 1 failed. The audit append-only test
  failed because initializing the role after migration re-granted privileges the
  audit migration had revoked. That test passed on a clean database initialized
  in the documented order (role first, then migrations).
- Original PR CI run 52363334564 passed the web and API jobs, including 364
  API tests, 1 skip and 5 cross-tenant checks.
- Merged main at 4a80181, preserving both sets of changelog and decision
  entries and removing a stray conflict marker. Six focused tests passed,
  including a new regression test for duplicate IDs and the migration chain.

## Left to do / follow-ups

- Human review and merge into main.
