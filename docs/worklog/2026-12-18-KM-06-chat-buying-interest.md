# KM-06 — Consented Kisan Mitra buying requests

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/km-06-consented-chat-routing`
- **Status:** implemented and verified in the targeted suite, pending human review

## What was done

- Added private buyer-interest drafts from named models and explicit timelines in chat.
- Showed the model, timeline and versioned consent language. A separate farmer-authorized action records consent and routes the request. Repeating the consent action returns the existing result.
- Created Kisan Mitra leads only for the selected dealer, surfaced their source in the dealer UI, and used the existing waitlist when no dealer matched.

## Decisions made

- Use the existing buying-interest table, ranking, route creation, and dealer dashboard.
- Keep private drafts in farmer scope and chat text out of dealer records. The migration refuses to discard drafts during a downgrade.

## Tests run and results

- PostgreSQL fresh upgrade to 0030, downgrade to 0029, and re-upgrade passed with the test schema.
- 25 focused tests passed, including denied consent, consent ownership, storage of the exact consent, waitlisting, and dealer visibility.
- Chrome at 360×800 passed the defer, explicit consent, and waitlist UI in en, hi, and mr.
- Ruff and format checks passed for 11 files. Targeted mypy passed for seven files, and TypeScript type-check passed.
- Full API suite on revision 0030: 327 passed with 18 deprecation warnings.

## Left to do / follow-ups

- Human review and a staging migration rehearsal. Dedicated assignment and reroute WhatsApp notices remain in KM-07.
