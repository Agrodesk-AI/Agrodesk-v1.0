# Progress

Short status for anyone (human or agent) opening the repo. History lives in `docs/worklog/`; the full checklist lives in `docs/ROADMAP.md`. Update this file only when Now, Next or Blockers change.

**Last updated:** 2026-12-19 by OpenCode (REPO-06 roadmap audit)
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
- REPO-06 roadmap audit corrected the “Built” lines and stale tasks against the code. CI is on (REPO-07, #15 merged); PRs #16 (VOICE-01 ADR) and #17 (REPO-06 audit) await merge.

## Now (S0)

- REPO-01 Verify and review the integration PR before merging to `main`
- AGT-01, KM-01, WA-01, VOICE-03 Vendor decisions (LLM, embeddings, BSP, telephony; voice STT/TTS is Sarvam)
- AUTH-01, AUTH-02 Clerk instances and Google OAuth app
- INFRA-01 AWS account setup
- MOB-01 Expo scaffold
- REPO-12 Restore `AGRODESK_PROJECT.md` (referenced by AGENTS.md but missing) or fix the reference

## S2 sprint branch

- AGT-08 implemented on the reconciled farmer and REPO-01 baseline.
- DWEB-06, KM-05 web chat, and KM-06 consented routing are implemented. DWEB-01 and DWEB-04 are implemented and verified in focused tests. DWEB-07 and DWEB-02 are browser-verified. AGT-05 and AGT-06 are implemented and verified. KM-07 is next.

## Next (S1)

- AUTH-03..10 Clerk across API and web
- ONB-01..05 Role selection and onboarding
- INFRA-02..04 Staging on AWS
- MOB-02, MOB-03 Mobile sign-in and onboarding

## Blockers and waiting on outside parties

- KM-07 awaits approval for the dealer opt-in migration and cross-tenant routing changes.

- The REPO-01 draft awaits Python type-check fixes, web lint setup, staging validation, and human review.

- WhatsApp BSP approval and Meta business verification (start in S0)
- Google OAuth brand verification for production
- Legal review for the calling bot (TRAI/DND, recording)
- Check Clerk SMS delivery and DLT needs for Indian numbers (AUTH-11)

## Key links

- Roadmap doc: https://claude.ai/artifact/E1F5VbB3nKXiKsTGfYe6BH
- Jira: https://agrodesk.atlassian.net (project KAN)
- Design docs: see `docs/design/README.md`
