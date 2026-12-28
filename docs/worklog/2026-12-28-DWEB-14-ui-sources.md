# DWEB-14: Web design sources

- **Date:** 2026-12-28
- **Who:** Codex
- **Branch / PR:** dweb-14-ui-sources, based on dweb-13-public-pages
- **Status:** partly done

## What was done

- Registered AffectUI, HorizonX and BeUI with project Codex. Pointed shadcn to apps/web and added React Bits and Kobra registry definitions.

## Files changed (main ones)

- .codex/config.toml, apps/web/components.json and apps/web/.env.example

## Decisions made

- See DWEB-14 in DECISIONS.md. Left the duplicated BeUI address under one name.

## Tests run and results

- Codex listed all four servers. AffectUI and BeUI returned tools. HorizonX returned HTTP 401.
- shadcn view resolved @react-bits/SplitText-TS-TW. Kobra correctly requested KOBRA_TOKEN.
- Web lint exited 0. Landing Playwright tests passed 4/4. Typecheck reported six existing recovery errors tracked under DWEB-12.

## Left to do / follow-ups

- Authenticate HorizonX, confirm ArcUI and install @kobra/agent-map once licensed access is available.

## Notes for the next person or agent

- Start a new Codex session from the repository root to load the new servers. Run component commands from apps/web.
