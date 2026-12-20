# AGT-09: Customer support backend with triage, own-record checks and dealer handoff

- **Date:** 2026-12-20
- **Who:** OpenCode
- **Branch / PR:** sprint/agt-support-recovery / pending
- **Status:** done

## What was done

- Added migration `0032_support_cases` with `support_cases` and `support_case_events`
  (dealer-scoped, `FORCE ROW LEVEL SECURITY` with tenant + platform-admin policies,
  reversible `downgrade`). `case_no` is sequential per dealer and idempotency is enforced
  by `(dealer_id, idempotency_key)` and `(case_id, idempotency_key)`.
- Added `SupportCase` / `SupportCaseEvent` models and Pydantic schemas.
- Added deterministic keyword triage in `support_triage.py` (en/hi/mr, explicit category
  wins, urgency keywords, localised acknowledgement with case number and no price,
  discount, delivery, subsidy or resolution-time promises).
- Added `support_service.py` and `routers/support.py`:
  - Farmer `/v1/farmer/support/*` endpoints run on the platform session and authorise
    every request through the signed-in account's phone against the account's own
    `customers` rows. `dealer_id` always comes from the resolved customer row, never
    from the request. Covers dealer lookup, case create/list/get, customer messages,
    own service job status (no estimate/final amounts) and parts availability (no
    prices, LIKE wildcards escaped).
  - Dealer `/v1/support/*` endpoints run on the tenant session with roles
    `owner, sales, service`: summary, filtered case list (`open/unassigned/mine/all`),
    detail, take-over, owner-only assign, idempotent staff reply, and status
    transitions (`resolved`/`closed`/reopen) with timeline events.
- Adapted the Pipecat customer-support prototype ideas (lookup by phone, own open jobs,
  parts search without prices, ticket logging) onto the current customer, service,
  parts and inbox services; no voice-branch code was merged.

## Files changed (main ones)

- `apps/api/alembic/versions/0032_support_cases.py`
- `apps/api/app/models/support.py`, `apps/api/app/models/__init__.py`
- `apps/api/app/schemas/support.py`
- `apps/api/app/services/support_triage.py`, `apps/api/app/services/support_service.py`
- `apps/api/app/routers/support.py`, `apps/api/app/main.py`
- `apps/api/tests/test_support.py`, `apps/api/tests/conftest.py`

## Decisions made

- Farmer support endpoints use the platform session plus explicit phone-ownership
  checks because `customers`, `service_jobs` and `parts_inventory` have no farmer RLS
  policy; dealer endpoints rely on tenant RLS.
- Triage and acknowledgements are deterministic code (no LLM call), so tests are
  reproducible and no commercial promise can slip into an acknowledgement.

## Tests run and results

```
cd apps/api && ruff check .
All checks passed!

cd apps/api && mypy app/models app/schemas app/data
Success: no issues found in 68 source files

alembic downgrade 0031 && alembic upgrade head
downgrade 0032 -> 0031 OK; upgrade 0031 -> 0032 OK

TEST_DATABASE_URL=...agrodesk_test LLM_PROVIDER=fake pytest -q tests/test_support.py
3 passed in 3.97s
```

## Left to do / follow-ups

- Web UI is delivered under AGT-10.
- Outbound channel notifications (WhatsApp/SMS/callbacks) remain follow-on channel work.

## Notes for the next person or agent

- Case timeline ordering uses distinct timestamps for the initial `created` and
  `acknowledged` events so ordering is stable inside one transaction.
- `support_case_events.idempotency_key` is namespaced `staff:<user_id>:<client_key>`
  for replies; farmer case create uses `farmer:<customer_id>:<client_key>`.
