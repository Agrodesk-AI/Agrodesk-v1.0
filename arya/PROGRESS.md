# Arya's progress

Last updated: 2026-12-10

Status keys: `todo` · `in progress` · `blocked` · `done`

## In progress
| Task | Status | Started | Notes / plan |
|---|---|---|---|
| Onboard to the codebase | done | 2026-12-10 | Full read; summary in `CONTEXT.md` |
| E8 Mitra lead agent on WhatsApp | in progress | 2026-12-10 | Branch `feat/Mitra-Agent`. Plan in `upgrades/2026-12-10-e8-mitra-agent.md`. M0 decided (Claude + LangGraph). M1 plumbing done 2026-12-10. M2 core graph done 2026-12-12. M3 lead lifecycle done 2026-12-12. M4 dealer screens + evals done 2026-12-12. M5 (real vendors: Claude key, Langfuse, WhatsApp BSP) waits for approval |

## Up next (candidates pulled from `docs/PROGRESS.md` → Next)
| Task | Status | Notes |
|---|---|---|
| Fix 4 failing `tests/test_kb.py` tests (`float * Decimal` TypeError in KB search) | done | Fixed 2026-12-12 as part of Mitra M2 |
| Dealer UI for service areas + admin dealer-verify UI | todo | APIs exist, no UI |
| Admin UIs for moderation queue, trust flags, rental disputes | todo | API only today |
| Lead routing gaps (WhatsApp notices, dealer win/loss closing farmer interest, declined consent) | todo | See `docs/PROGRESS.md` |
| Not-yet-started v2 features: Yojana subsidies, expert Q&A, voice/STT | todo | Designed in `docs/SYSTEM_DESIGN_v2.md` §3.6, §3.9, §3.10 |

## Blocked
| Task | Blocked on |
|---|---|

## Done
| Task | Finished | Changelog entry |
|---|---|---|
| Create `arya/` tracking folder | 2026-12-10 | CHANGELOG 2026-12-10 |
