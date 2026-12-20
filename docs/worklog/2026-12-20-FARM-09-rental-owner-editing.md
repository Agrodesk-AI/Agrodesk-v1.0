# FARM-09 — Edit rental terms and show them before booking

- **Date** 2026-12-20
- **Who** Codex
- **Branch** `codex/farm-09-rental-owner-editing`
- **Status** done

Owners can edit the rate, billing unit, and operator and fuel inclusions from My equipment. The booking sheet shows the current rate and inclusions above the dates. Both date controls fit in the mobile booking sheet.

The Stitch export supplied only dealer screens. This update takes its pill-shaped actions from the export and reuses the app's existing farmer navigation, components, colors, and rental API.

- Playwright passed at 360 × 800, including the verified badge, rental terms, owner's edit, and the booking date viewport check.
- A live browser run with two synthetic accounts confirmed that edits persisted after reload, the renter saw the updated terms and requested the equipment, and the owner could see the request.
- ESLint, TypeScript, and Git whitespace checks passed.
