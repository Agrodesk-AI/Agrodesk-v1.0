# DWEB-18 farmer rental discovery

- **Date** 2026-12-29
- **Who** Codex
- **Branch** dweb-18-farmer-rental
- **Status** Rental discovery implemented. Broader rollout in progress.

## What changed

Compared the two rent-equipment Stitch screens with the existing farmer rental route. Search matches the loaded listings by title, localized equipment type and tehsil. Equipment and date filters remain available. Listings have a full-width request action. Bookings and posted needs sit beside desktop results and follow them on small screens, with an active-bookings shortcut.

## Files and decisions

Updated the rental page, the three web translation catalogs and the farmer rental browser suite. Search operates on the listing response already scoped by the API. No API or schema changes.

## Verification

Chrome passed all four rental tests in 10.4 seconds using synthetic responses. The English layout passed at widths of 360, 768 and 1366 pixels. Tests covered search, empty results, equipment terms, booking-sheet access and cancellation retries in English, Hindi and Marathi. Web lint passed with existing warnings. Web type-check reported the six previously recorded recovery errors. Scoped whitespace check passed.

## Follow-up

Human review and the remaining DWEB-18 routes are pending.
