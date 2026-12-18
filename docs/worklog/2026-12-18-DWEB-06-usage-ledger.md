# DWEB-06 — Dealer usage ledger

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/dweb-06-usage-ledger`
- **Status:** implemented and verified in the targeted suite, pending human review

## What was done

- Added the tenant-scoped PostgreSQL ledger, the usage API summary, and localized dashboard warnings.
- Enforced hard limits at the Riva, WhatsApp outbox, and knowledge-base upload entry points.
- Corrected the old Mitra prompt-name assertion discovered during the AGT-08 full suite.

## Files changed

- Alembic 0029, ledger model and service, usage and dashboard APIs, Riva, outbox and knowledge-base services, dashboard UI, locale catalogs, and API tests.

## Decisions made

- Use UTC months and seed a new row from existing consumption. Carry configured limits into successive months.
- Count stored KB chunk text bytes and committed WhatsApp sends. Riva adds provider-reported tokens after an admitted run.

## Tests run and results

- PostgreSQL + pgvector fresh migration to 0029, downgrade to 0028 and re-upgrade passed.
- 53 focused API tests passed, including RLS read, update and insert isolation, hard-limit blocking, and storage release.
- TypeScript type-check passed. Chrome with mocked data verified both warnings at 360×800 in en, hi, and mr.
- The full AGT-08 suite reported 319 passes and one stale prompt-name expectation. The corrected test passed in this task’s focused suite.

## Left to do / follow-ups

- Human review and staging migration rehearsal.
