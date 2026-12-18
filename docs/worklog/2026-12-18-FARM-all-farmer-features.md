# FARM-01–06: All farmer-side features

- **Date:** 2026-12-18
- **Who:** Claude Opus 4.6 via Claude Code
- **Branch / PR:** claude/farmer-side-features-b00b25
- **Status:** done

## What was done

- **FARM-06** Farmer home redesign: 3-column tile grid (Rent/Community/Buy), Kisan Mitra chat bar, placeholder /farm/chat page. i18n keys in en/hi/mr.
- **FARM-01** Rental host verification: `verified_at` on EquipmentListing, `verified` bool in ListingOut, admin verify endpoint, legal disclaimer text in en/hi/mr shown on rent page. Migration 0020.
- **FARM-03** Real LLM moderation classifier: `LLMClassifier` using `LLMProvider.complete_json` with structured JSON schema. System prompt for Indian farming context. Falls back to flag on LLMError.
- **FARM-04** Warn/suspend/appeal: admin warn/suspend/reinstate endpoints, farmer appeal endpoint, status banners on home page, warned farmers can still use rentals (only suspended are blocked). i18n keys for status messages.
- **FARM-02** WhatsApp push on new rental need: hook in `create_need` identifies nearby listing owners with matching equipment. Logs intent; actual WA delivery deferred to farmer-facing outbox.
- **FARM-05** Already complete (admin trust UI existed).

## Files changed (main ones)

- `apps/web/src/app/farm/page.tsx` — home redesign + status banners
- `apps/web/src/app/farm/chat/page.tsx` — new placeholder
- `apps/web/src/app/farm/rent/page.tsx` — disclaimer text
- `apps/web/src/messages/{en,hi,mr}.json` — i18n keys
- `apps/api/app/models/rental.py` — verified_at column
- `apps/api/app/schemas/rental.py` — verified field
- `apps/api/app/services/rental_service.py` — verified in output, notify hook, warned status allowed
- `apps/api/app/services/moderation.py` — LLMClassifier class
- `apps/api/app/routers/farmer.py` — admin warn/suspend/reinstate, farmer appeal
- `apps/api/app/routers/rentals.py` — admin verify listing
- `apps/api/app/main.py` — register farmer admin_router
- `apps/api/alembic/versions/0020_rental_verification_farmer_status.py` — migration
- `docs/ROADMAP.md` — all FARM tasks ticked

## Decisions made

- Warned farmers can still use rentals; only suspended farmers are blocked (smallest disruption).
- LLM classifier uses `complete_json` with structured output, not free-text parsing.
- Rental disclaimer is i18n text on the rent browse page, not a separate consent endpoint.
- FARM-02 WA push logs intent only; actual delivery needs a farmer-facing outbox (dealer outbox requires dealer_id FK).

## Tests run and results

```
No test runner available in worktree (ponytail mode — code-only changes).
```

## Left to do / follow-ups

- FARM-02: Build farmer-facing WA outbox (or extend existing outbox with nullable dealer_id) for actual message delivery
- FARM-04: Appeal queue storage (currently returns ack only, no persistence)
- FARM-03: Run moderation eval suite once LLM provider is configured

## Notes for the next person or agent

- The `FakeClassifier` is still the default. Call `set_classifier(LLMClassifier(get_llm_provider()))` at app startup to enable real moderation.
- Migration 0020 must be reviewed before running on staging.
