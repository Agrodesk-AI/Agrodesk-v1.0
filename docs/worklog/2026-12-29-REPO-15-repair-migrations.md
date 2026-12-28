# REPO-15: Repair duplicate Alembic revision 0032

- **Date:** 2026-12-29
- **Who:** Codex
- **Branch / PR:** repo-15-repair-migrations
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
- API pytest is running against disposable PostgreSQL and Redis.

## Left to do / follow-ups

- Human review and merge into main.
