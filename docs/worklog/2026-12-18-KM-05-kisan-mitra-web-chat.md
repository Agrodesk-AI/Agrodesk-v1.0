# KM-05 — Kisan Mitra web chat

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/km-05-kisan-mitra-chat`
- **Status:** web sprint scope verified, roadmap item partly done

## What was done

- Added the authenticated farmer chat endpoint and web UI with input, message history, sending and retry feedback, optional audio playback, and microphone input on compatible browsers.
- Routed scheme questions to date- and LGD-state-aware public guidance, model questions to the shared catalogue, and other supported questions to shared knowledge.
- Added the OpenAPI-generated web contract and an idempotent loader for the packaged scheme records.

## Decisions made

- Use browser recognition for the web mic. The farmer can review recognized text before sending.
- Keep scheme results deterministic and restrict RAG to shared records. The chat never reads a dealer’s catalogue overlay.

## Tests run and results

- 29 focused API tests passed, including farmer access, cross-tenant knowledge isolation, location-scoped schemes and catalogue handling.
- The scripted guardrail eval accepted grounded knowledge and blocked prompt-injection requests and five unsafe generated replies. Live LLM evaluation remains pending.
- Ruff checks and format check passed for the 12 edited Python files. Targeted mypy passed for nine files and TypeScript type-check passed.
- Chrome smoke test passed at 360×800 in en, hi, and mr. It covered typing and mocked microphone recognition, two turns, and 48px controls.

## Left to do / follow-ups

- Android chat and Sarvam voice are still open in KM-05. Test physical microphones and a live LLM in staging.
