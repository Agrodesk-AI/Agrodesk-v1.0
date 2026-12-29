# DWEB-18 dashboard comparison

- **Date** 2026-12-29
- **Who** Codex
- **Branch** dweb-18-stitch-rollout
- **Status** Dashboard pass complete. Broader rollout in progress.

## What was done

Compared the farmer phone and desktop Stitch homes and both dealer dashboard references in UI Tempates. Grouped the farmer portrait, greeting, location and conversation controls into one banner. Split the four dealer lead KPIs into distinct cards, increased the refresh target to 48 pixels and allowed attention links to wrap into pills at wider widths.

## Files changed

The two dashboard pages, their Playwright suite, the roadmap and the changelog.

## Decisions

Kept the existing destinations and financial definitions. DWEB-16 covers selling and local listings. DWEB-17 covers consolidated figures and tractor filters.

## Tests run and results

- Chrome Playwright dashboard suite with synthetic API responses. Six tests passed in 16.7 seconds. Both roles in English, Hindi and Marathi at 360 × 800, 768 × 800 and 1366 × 800. Checked overflow, grid reflow, farmer conversation entry, dealer profile keyboard return, navigation and unavailable totals.
- Inspected the six English viewport screenshots against the local references. Captured all 18 role, locale and viewport combinations. Screenshot output was placed outside the web source tree after hot reload interrupted an earlier run.
- Web lint passed with nine existing warnings in other screens. Web type-check reported the six previously documented recovery errors in recovery-mobile.spec.ts and recovery/recommendations/page.tsx.
- Git whitespace check passed.

## Follow-ups

Review the dashboard changes with the rest of the staged DWEB-18 rollout. The broader route review and human review remain pending.

## Farmer catalogue follow-up

Followed the farmer dashboard shortcut to the catalogue. Put model search first, grouped the used-stock and dealer-contact links into 48-pixel BoardUI controls, and applied the shared heading and specification text styles to model cards. The contact link continues to open the buying request form.

The farmer catalogue Playwright suite passed all three locale tests in Chrome in 12.4 seconds. At 360, 768 and 1366 pixels the first row contained one, two and three models respectively. The tests checked page overflow and both link target heights in each layout. They also covered retry, multi-term search, empty results and link destinations using synthetic data. Web lint passed with existing warnings. Web type-check reported the same six recovery errors. The scoped whitespace check passed.

## Farmer buying request follow-up

Compared both buying references in UI Tempates. The desktop mockup shows a request form and active requests. The phone mockup shows tractor discovery. Adapted the request form to stack on phone and tablet, with the existing interest list alongside it on desktop. Added the used-stock link, multiline notes, labeled fields, keyboard-operable selection chips and localized empty states. The form continues to display the permission text supplied by the API.

Updated the buying page, farmer layout, shared interest list, three locale catalogs and the buying request browser test. Chrome verified all three languages at 360 × 800, 768 × 1024 and 1366 × 900 with synthetic data. Checked reflow, populated and empty request lists, keyboard selection, multiline notes, permission-gated submission, request payload and return to the farm home. The final buying and dashboard run passed nine tests in 22.5 seconds. Web lint passed with existing warnings. Web type-check reported the same six unrelated recovery errors. Scoped whitespace check passed.
