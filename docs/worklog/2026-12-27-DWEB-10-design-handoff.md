# DWEB-10: Shared web design and dashboard references

- **Date:** 2026-12-27
- **Who:** Codex
- **Branch / PR:** dweb-10-design-handoff / local
- **Status:** done (documentation and concepts)

## What was done

- Recorded farmer and dealer journeys, responsive layouts, roles, verification, inventory, AI handoffs and implementation checks. Linked the guide from agent startup instructions and the design index.

## Files changed (main ones)

- DESIGN.md, AGENTS.md, docs/design/README.md and two dashboard PNGs under docs/design.

## Decisions made

- Recorded the shared web direction in DECISIONS. Preview values are illustrative. Live dashboard implementation is separate.

## Tests run and results

```
DESIGN.md local paths: 18 checked, 0 missing. Both PNG hashes match the reviewed previews.
apps/web Playwright screen-states.spec.ts on Edge: 8 passed (11.3s).
apps/web npm run lint: failed, existing irregular whitespace in leads/import/page.tsx:51.
apps/web npm run typecheck: failed, existing recovery test translations and missing recovery type exports in the local worktree.
```

## Left to do / follow-ups

- DWEB-11 covers the shared styling foundation. DWEB-12 tracks the web check failures. Branch review and integration are pending.

## Notes for the next person or agent

- Check local changes before syncing. At handoff, root BoardUI styles and recovery work were untracked. The task branch started at b64af63, matching the locally cached origin/main.
