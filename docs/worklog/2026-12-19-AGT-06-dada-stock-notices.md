# AGT-06 — Dada stock notifications

- **Date:** 2026-12-19
- **Who:** Codex
- **Branch / PR:** `codex/agt-06-dada-stock-notices`
- **Status:** implemented and verified locally, pending human review

## What was done

Enabled matched stock notifications through the same stock creation service used by direct entry and bulk imports. The outbox rechecks the current lead, listing, consent, agent switch, and rolling seven-day cap at delivery.

## Tests run and results

- 26 focused stock, Dada, outbox and S3 tests passed.
- Dada tests covered concurrent creation, dealer isolation, explicit consent during an open session, weekly rollover, and withdrawal after queueing.
- Ruff and targeted mypy passed. WhatsApp test delivery used the fake provider.

## Left to do / follow-ups

- Human review and staging verification with an approved WhatsApp template. KM-07 is next.
