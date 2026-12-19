# AGT-05 — Munshi owner reports

- **Date:** 2026-12-19
- **Who:** Codex
- **Branch / PR:** `codex/agt-05-munshi-owner-answers`
- **Status:** implemented and verified locally, pending human review

## What was done

Added the owner-only Munshi API and a versioned classifier that chooses among fixed overdue, lead, staff, service and dues reports. Reused existing dealer-scoped reporting and the token ledger.

## Tests run and results

- 25 focused API tests passed, including dealer and role isolation, all five reports, injection and private request rejection, provider prompt restrictions, usage limits, and kill switches.
- Targeted mypy passed for four source files. Ruff and format checks passed for all six changed Python files.
- Full API suite on the Munshi stack: 331 passed with 18 deprecation warnings.
- The versioned prompt was exercised with a scripted provider. Live-provider scoring remains pending.

## Left to do / follow-ups

- Human review and live-provider verification. AGT-06 is next.
