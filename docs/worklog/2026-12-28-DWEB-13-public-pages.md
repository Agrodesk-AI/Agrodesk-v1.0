# DWEB-13: Public landing pages

- **Date:** 2026-12-28
- **Who:** Codex
- **Branch / PR:** dweb-13-public-pages (local)
- **Status:** done, awaiting human review

## What was done

- Built the public homepage, farmer and dealer pages with six guided assistant demos, FAQs, preferences, dashboard links and scroll effects with a reduced motion fallback.
- Generated three scenes and two portrait sheets with Higgsfield Muse Image 2.0. Exported nine WebP assets.

## Files changed (main ones)

- apps/web/src/app, src/components/landing, src/messages, public/landing and e2e/landing.spec.ts under apps/web. Updated DESIGN.md and project handoff notes.

## Decisions made

- See DWEB-13 in docs/DECISIONS.md. Demos are scripted examples with AGT-15 display names. No production prompts or customer records changed.

## Tests run and results

```
npm run lint — no errors, existing warnings on unrelated pages
npm run typecheck — working directory has missing recovery translations and types (DWEB-12)
Tracked web snapshot using installed dependencies — typecheck passed, npm run build passed (38 static pages)
Playwright on Edge, landing.spec.ts and appearance.spec.ts — 7 passed, including en/hi/mr at 360x800
```

## Left to do / follow-ups

- Review screenshots and diff. ONB-01 through ONB-03 cover role selection, signup and joining a dealership.

## Notes for the next person or agent

- Review /, /farmers#demo and /dealers?agent=neel#demo. The login page currently uses the existing OTP flow and ignores the role hint.
