# DWEB-11: Web component and appearance foundation

- **Date:** 2026-12-27
- **Who:** Codex
- **Branch / PR:** dweb-11-web-foundation / local
- **Status:** done, awaiting review

## What was done

- Migrated the web app to Tailwind 4 and added source-owned BoardUI foundations from the BoardUI registry. Connected System, Light and Dark with existing stored preferences across the application.
- Localized controls in English, Hindi and Marathi. Enabled browser zoom, kept sheet headings visible and added a progressive scroll fade. Escaped the existing BOM character in the CSV import regex to resolve a lint error.

## Files changed (main ones)

- apps/web dependencies, PostCSS and Tailwind config, src/styles, components, layouts, locale provider, catalogs and e2e/appearance.spec.ts.

## Decisions made

- See DWEB-11 in DECISIONS for dependency choices, compatibility and theme persistence.

## Tests run and results

```
Clean snapshot of tracked apps/web files: npm ci, npm run typecheck and npm run build passed. 36 static pages generated.
Shared worktree npm run lint: passed with 9 existing warnings.
Shared worktree npm run typecheck: 6 existing errors in untracked recovery test and recommendations route (DWEB-12).
Edge Playwright: 18 passed (screen states, dealer mobile, farmer catalogue, farmer rentals).
Edge Playwright appearance: 3 passed (en 360, hi 768, mr 1280).
Rental request sheet at 360 x 320 in light and dark: End and Home scrolled and reset the fade. Login visually checked at 360 x 800.
```

## Left to do / follow-ups

- DWEB-12 covers local recovery integration. DWEB-13 covers the public home and role pages.

## Notes for the next person or agent

- Run npm ci inside apps/web using its own lockfile. The tracked build excludes unrelated worktree-only recovery files. Review this branch separately from DWEB-10, already on main.
