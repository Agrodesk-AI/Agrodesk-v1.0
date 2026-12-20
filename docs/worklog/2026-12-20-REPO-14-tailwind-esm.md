# REPO-14 — Load the Tailwind animation plugin on Node 24

- **Date** 2026-12-20
- **Who** Codex
- **Branch** `codex/farmer-sprint-merge`
- **Status** verified locally

The TypeScript config now imports the existing animation plugin as an ES module. The previous `require()` raised a reference error when Node evaluated the config as ESM.

The Tailwind CLI compiled the stylesheet on Node 24. Playwright verified the catalogue heading styling at 360 × 800 in English, Hindi and Marathi.
