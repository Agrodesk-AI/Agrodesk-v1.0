# DWEB-01 — Dark-first dealer design system

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/dweb-01-dark-dealer-theme`
- **Status:** implemented and browser-verified, pending human review

## What was done

Introduced semantic theme tokens, audited dealer pages and their shared components, and added an accessible persistent theme toggle. Workshop cards follow the theme on screen and print on a light background.

## Tests run and results

- TypeScript type-check and Git whitespace check passed.
- Chrome passed dark default, light mode, reload persistence, and workshop print checks at 360×800 and 1280×800 in en, hi, and mr with synthetic API data.
- Verified the mobile theme control is at least 48×48 CSS pixels.

## Left to do / follow-ups

- Human review. DWEB-04 is next.
