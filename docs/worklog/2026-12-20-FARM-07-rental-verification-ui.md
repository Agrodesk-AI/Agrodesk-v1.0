# FARM-07 — Show rental verification and terms

- **Date:** 2026-12-20
- **Who:** Codex
- **Branch:** `codex/farm-07-rental-verification-ui`
- **Status:** done

The farmer rental list now displays the API's verified listing flag. The create-listing and booking forms display the existing rental terms before submission.

- The Playwright regression passed at 360 × 800. It checked the badge on verified listings and the terms in both forms.
- A seeded browser run passed phone sign-in, farmer onboarding, profile language changes, rental listing creation, community posting, and typed Kisan Mitra chat through dealer consent.
- The rental, retrieval, and catalogue API check passed all 20 tests. The broader farmer baseline passed 57 tests.
- ESLint, TypeScript, and Git whitespace checks passed.
