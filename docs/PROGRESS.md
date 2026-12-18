# Progress

Short status for anyone (human or agent) opening the repo. History lives in `docs/worklog/`; the full checklist lives in `docs/ROADMAP.md`. Update this file only when Now, Next or Blockers change.

**Last updated:** 2026-12-18 by Claude Opus (FARM-01–06 complete)
**Current sprint:** S0 Stabilise (21 Dec 2026 – 1 Jan 2027)
**Target:** production about 29 Mar 2027; early access to 23 Apr 2027; then open sign-up across India.

## Where we are

- Most dealer features (leads, tasks, inbox, dashboard, service, dues, used stock) and farmer features (profiles, rentals, community, trust, routing) exist as code. **All FARM-01–06 tasks complete** (verification, moderation, warn/suspend, WA hook, home redesign).
- Agents (Riva, Munshi, Dada) run against a **fake LLM**; no real LLM, embedding or WhatsApp provider is connected yet.
- Auth is still our own phone OTP; moving to **Clerk (Google, email and phone OTP)** with a Farmer or Dealer choice at sign-up.
- Android app: design only, no code yet.
- No AWS environment yet; local Docker Compose only.
- 147 files are uncommitted on a local machine and `Dealer-end-Features` is not merged.

## Now (S0)

- REPO-01 Commit and merge outstanding work
- REPO-03 Add this workflow (AGENTS.md, ROADMAP, PROGRESS, DECISIONS, worklog)
- AGT-01, KM-01, WA-01, VOICE-03 Vendor decisions (LLM, embeddings, BSP, telephony; voice STT/TTS is Sarvam)
- AUTH-01, AUTH-02 Clerk instances and Google OAuth app
- INFRA-01 AWS account setup
- MOB-01 Expo scaffold

## Next (S1)

- AUTH-03..10 Clerk across API and web
- ONB-01..05 Role selection and onboarding
- INFRA-02..04 Staging on AWS
- MOB-02, MOB-03 Mobile sign-in and onboarding

## Blockers and waiting on outside parties

- WhatsApp BSP approval and Meta business verification (start in S0)
- Google OAuth brand verification for production
- Legal review for the calling bot (TRAI/DND, recording)
- Check Clerk SMS delivery and DLT needs for Indian numbers (AUTH-11)

## Key links

- Roadmap doc: https://claude.ai/artifact/E1F5VbB3nKXiKsTGfYe6BH
- Jira: https://agrodesk.atlassian.net (project KAN)
- Design docs: see `docs/design/README.md`
