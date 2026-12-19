# REPO-06: Audit roadmap "Built" lines against the code

- **Date:** 2026-12-19
- **Who:** OpenCode
- **Branch / PR:** `repo-06-roadmap-audit` / #17 (merged 2026-12-20)
- **Status:** done — merged to `main`

## What was done

- Walked every ROADMAP section against the code on `main` (no `TODO`/`FIXME`/`NotImplementedError` markers exist in app code, so the checklist, not inline stubs, is the backlog).
- Corrected the “Built” lines that no longer matched the code: REPO, AGT (Mitra → Riva), KM (subsidy rules engine is finished), WA (Meta Cloud API + Gupshup adapters exist).
- Struck **REPO-02** (commit subsidy migration 0011): 0011 was deliberately skipped — `0012_owner_brief.py` sets `down_revision = "0010"` and the subsidy tables ship in `0027_subsidy_schemes.py`. `0011_subsidy.py` exists only on the unmerged farmer-side branch.
- Ticked **REPO-03** after adding the missing `.github/copilot-instructions.md` (points at `AGENTS.md`). All listed workflow files were already on `main`.
- Ticked **DWEB-09** after review: `dues_service.py` already creates one pending `dues_followup` task per open due, reschedules by outcome and moves the task on reassignment; `tests/test_service_dues.py` covers it. No code change needed.
- Kept partly built tasks unticked and added a sub-bullet saying exactly what is left:
  - **REPO-05**: `quick-add.spec.ts` exists but skips without `E2E_OWNER_FIXED_CODE`; no seed script.
  - **DWEB-05**: admin pages for dealer verification, disputes, moderation and trust exist; creating dealers, KB loading, templates and usage views are missing.
  - **ONB-04**: admin verification queue exists and routing excludes unverified dealers; agents do not check `dealer.verified_at`.
  - **ONB-07**: LGD location model and CSV import/neighbour endpoints exist (`routers/locations.py`); real all-India data is not loaded.
  - **LAUNCH-01**: self-serve onboarding API and verification queue exist; document checks and public sign-up wait on AUTH/ONB.
  - **ONB-02**: `POST /v1/farmer/onboard` creates a profile (name, language, tehsil, village, DOB); farm size, crops, WhatsApp consent and the wizard are missing.
  - **ONB-03**: onboarding API exists (start, contact hours, service areas, invite-staff rows, submit, status, admin approve/reject); role gate, Clerk auth and invite acceptance remain.
  - **WA-05**: API (`routers/whatsapp_setup.py`) exists; web UI and approved templates remain.
  - **AGT-02**: providers, timeouts/retries and cheap→strong routing exist and are tested; provider-level fallback and the production provider (AGT-01) remain.
  - **KM-02**: pgvector column and cosine hybrid search already in `0005_knowledge.py` / `kb_service.py`; HNSW index and benchmark remain.
  - **TEST-01**: Postgres + Redis + fakes + cross-tenant tests exist; Clerk test tokens remain.
  - **TEST-02**: three env-gated specs exist; sign-up → role → onboarding flow awaits AUTH/ONB.
  - **LAUNCH-02**: routing, service areas, brand matching and SLA re-route exist; real LGD data load remains (ONB-07).
- Added **REPO-12** for two documentation findings: `AGRODESK_PROJECT.md` is referenced by `AGENTS.md` §1/§3 but was never committed, and a stale root `PROGRESS.md` (15 Dec build log) sits next to `docs/PROGRESS.md`. Deleting files needs human approval, so it is a task, not a change.
- ID choice: REPO-12 leaves REPO-09/10/11 to PR #15 (CI follow-ups: full mypy, web ESLint config, live eval gate), so the two PRs do not collide on task IDs.
- Deliberately did **not** touch the VOICE section or the REPO-07 line in `docs/ROADMAP.md`: PR #16 (VOICE-01 ADR) and PR #15 (REPO-07) own those lines. Merge order: land #15 and #16 first; rebase this branch if GitHub reports a conflict.

## Files changed (main ones)

- `docs/ROADMAP.md`
- `.github/copilot-instructions.md` (new)
- `docs/PROGRESS.md`
- `CHANGELOG.md`
- `docs/worklog/2026-12-19-REPO-06-roadmap-audit.md` (new)

## Decisions made

- No DECISIONS entry: documentation accuracy fix, no interface, dependency, prompt or architectural choice.
- Verified before ticking: REPO-03 file list, DWEB-09 follow-up scheduling and tests. Everything else stayed unticked with an explicit remainder.

## Tests run and results

```
git diff --check                         -> clean
ROADMAP duplicate task-ID check          -> no duplicates
ruff check . (apps/api)                  -> All checks passed (no Python changed)
markdown links/paths referenced in ROADMAP -> checked present (except AGRODESK_PROJECT.md, tracked as REPO-12)
```

No runtime code changed, so no new pytest cases.

## Left to do / follow-ups

- REPO-12: restore `AGRODESK_PROJECT.md` or drop the reference; decide on stale root `PROGRESS.md` (deletion needs your approval).
- REPO-01 draft still needs Python type-check fixes, web lint setup, staging validation, human review.
- Remaining unticked tasks keep their sub-bullets as the acceptance remainder.

## Notes for the next person or agent

- After this audit: 22 ticked, 1 struck (REPO-02), 86 open. Unticked tasks with no code at all: AUTH-01..11, MOB-01..11, INFRA-01..09, SEC-01..05, VOICE-02..06 (VOICE-01 decision in PR #16), AGT-01/04/07, KM-01/05/07/08, WA-01..04, DWEB-03/08, ONB-01/05/06/08, TEST-03..05, LAUNCH-03..08. Unticked with a partial sub-bullet: REPO-05/12, ONB-02/03/04/07, DWEB-05, AGT-02, KM-02, WA-05, TEST-01/02, LAUNCH-01/02. Open items owned by other open PRs: REPO-07 (PR #15, adds REPO-09/10/11) and VOICE-01/03/04 (PR #16).
- Code that exists only on unmerged branches: `0011_subsidy.py` (farmer-side branch) and the Pipecat voice prototype (reviewed in PR #16) — do not treat either as built on `main`.
- `packages/agents/` is an empty `.gitkeep`; the working agents live in `apps/api/app/agent` and `apps/api/app/services`. `apps/workers/` in the AGENTS map does not exist; workers live in `apps/api/app/jobs`.
