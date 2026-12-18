# AGT-08 — Riva monthly token budget

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/agt-08-token-budget`
- **Status:** implemented and verified in the targeted suite, pending human review

## What was done

- Reconciled farmer and dealer migrations on the draft REPO-01 base.
- Added optional dealer budgets, token accounting, and a retry-safe monthly reset.
- Verified budget exhaustion blocks the LLM, concurrent workers for one dealer share a budget, and other dealers remain independent.

## Files changed

- Alembic revisions 0026–0028, dealer and agent-run models, Riva service and Celery jobs, agent tests, and inbox catalogs.

## Decisions made

- Keep an explicit usage month in UTC. A run admitted below the cap can use its actual token count and cross the cap.
- Lock the dealer row during each run and keep Riva’s graph in dealer RLS scope.

## Tests run and results

- PostgreSQL 16 with pgvector: one Alembic head (0028). Fresh upgrade, rollback to 0025, and re-upgrade passed. Rehearsed the final 0028 downgrade and upgrade again after expanding the run-outcome constraint.
- Agent, agent eval, inbox, and outbox regression tests: 50 passed using a role without RLS bypass.
- Ruff checks and format check passed for 11 changed Python files. Repository-wide Ruff reported 35 findings in other files.
- Targeted mypy passed for five application files with missing third-party type information ignored.
- Fake-provider eval matched REPO-01 at 21/35 and all 21 guard cases passed. No live-provider eval was run.
- Parsed the en, hi, and mr catalogs and verified the new inbox outcome in all three.

## Left to do / follow-ups

- Human review and staging migration rehearsal remain. A database initialized from the farmer-only branch needs migration history reconciliation before it can advance.
- DWEB-06 follows AGT-08 and requires approval for its ledger migration and enforcement changes.
