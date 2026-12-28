# Progress

Short status for anyone (human or agent) opening the repo. History lives in `docs/worklog/`; the full checklist lives in `docs/ROADMAP.md`. Update this file only when Now, Next or Blockers change.

**Last updated:** 2026-12-20 by OpenCode (post-merge status)
**Current sprint:** S0 Stabilise (21 Dec 2026 – 1 Jan 2027)
**Target:** production about 29 Mar 2027; early access to 23 Apr 2027; then open sign-up across India.

## Where we are

- Most dealer features (leads, tasks, inbox, dashboard, service, dues, used stock) and farmer features (profiles, rentals, community, trust, routing) exist as code.
- Fake providers remain the dev defaults. The REPO-01 integration includes real provider adapters pending live validation and vendor selection.
- FARM-01–06 are included in the S2 integration.
- Auth is still our own phone OTP; moving to **Clerk (Google, email and phone OTP)** with a Farmer or Dealer choice at sign-up.
- Android app: design only, no code yet.
- No AWS environment yet; local Docker Compose only.
- The REPO-01 draft combines `Dealer-end-Features` with reviewed source from the preserved `local-docs-edits` stash.
- CI is live on every PR (REPO-07): lint, scoped mypy + web type-check, Postgres 16 + pgvector + Redis, migrations, full pytest, explicit cross-tenant run, offline eval smoke.
- Roadmap audited against the code (REPO-06, #17 merged): “Built” lines and tasks corrected; REPO-03, REPO-06, REPO-07 and DWEB-09 ticked; REPO-02 struck; partials annotated.
- VOICE-01 decision recorded in `docs/DECISIONS.md` (#16 merged): one Pipecat + Sarvam stack, unmerged prototype is the VOICE-04 starting point; retiring the separate agrodesk.xyz agent awaits founder sign-off.

## Now (S0)

- DWEB-15 has responsive farmer and dealer home screens on dweb-15-dashboards. Farmer selling, nearby results and consolidated tractor metrics remain open.

- DWEB-13 and DWEB-14 configuration are on main. AUTH-07 / ONB-01–03 web flows are in review on `auth-07-web-account-flows`. Phone OTP is still the development path. Clerk and independent brand checks remain open.

- REPO-01 Verify and review the integration PR before merging to `main`
- AGT-01, KM-01, WA-01, VOICE-03 Vendor decisions (LLM, embeddings, BSP, telephony; voice STT/TTS is Sarvam)
- AUTH-01, AUTH-02 Clerk instances and Google OAuth app
- INFRA-01 AWS account setup
- MOB-01 Expo scaffold
- REPO-12 Restore `AGRODESK_PROJECT.md` (referenced by AGENTS.md but missing) or fix the reference

## S2 sprint branch

- Farmer rental listing and need management, community appeals and pagination, and the tractor catalogue are verified together on the farmer integration branch.

- AGT-08 implemented on the reconciled farmer and REPO-01 baseline.
- DWEB-06, KM-05 web chat, and KM-06 consented routing are implemented. DWEB-01 and DWEB-04 are implemented and verified in focused tests. DWEB-07 and DWEB-02 are browser-verified. AGT-05 and AGT-06 are implemented and verified. KM-07 is next.

## Next (S1)

- AUTH-03..10 Clerk across API and web
- ONB-01..05 Role selection and onboarding
- INFRA-02..04 Staging on AWS
- MOB-02, MOB-03 Mobile sign-in and onboarding

## Blockers and waiting on outside parties

- REPO-15 Two committed Alembic revisions share 0032. Resolve the history before migrating a fresh environment.

- DWEB-14 needs HorizonX account authorization, a separate ArcUI URL and a local Kobra registry token for agent-map. Existing web pages remain usable.

- KM-07 awaits approval for the dealer opt-in migration and cross-tenant routing changes.

- The REPO-01 draft awaits Python type-check fixes, web lint setup, staging validation, and human review.

- Gupshup sandbox testing is deferred until the wallet is recharged. Live rental alerts also need sender onboarding, approved templates, and verified delivery and opt-out (FARM-02, WA-01/02).
- Google OAuth brand verification for production
- Legal review for the calling bot (TRAI/DND, recording)
- Check Clerk SMS delivery and DLT needs for Indian numbers (AUTH-11)

## Key links

- Roadmap doc: https://claude.ai/artifact/E1F5VbB3nKXiKsTGfYe6BH
- Jira: https://agrodesk.atlassian.net (project KAN)
- Design docs: see `docs/design/README.md`
