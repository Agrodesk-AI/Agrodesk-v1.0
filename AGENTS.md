# AGENTS.md — Agrodesk instructions for every coding agent

This file is the entry point for **any** coding agent (Claude Code, Codex, Cursor, Copilot, Gemini, Windsurf, Cowork) and for every human on the team. Read it fully before you change anything.

Agrodesk is an AI platform for **tractor dealers and farmers across India**. One multi-tenant product: any verified dealer in any state can sign up. Farmers use it on the web, in the Android app and on WhatsApp.

---

## 1. Start of every session (mandatory)

Read these, in this order, before you write code:

1. `AGENTS.md` (this file): rules and workflow.
2. `docs/PROGRESS.md`: where the project is right now, what is in flight, what is blocked.
3. `docs/ROADMAP.md`: the v1 checklist. Every task has an ID like `AUTH-03`.
4. `docs/DECISIONS.md`: decisions that override older text anywhere else.
5. The newest 5 files in `docs/worklog/`: what other people and agents did recently.
6. `AGRODESK_PROJECT.md`: the master brief (vision, data model, agent rules). Where it conflicts with `docs/DECISIONS.md`, the decision wins.

Then tell the human, in about 5 lines: where the project is, which ROADMAP task you will work on, and your plan. Wait for approval if the task touches auth, tenancy, migrations, billing, prompts or guardrails, or is over about 100 lines.

## 2. End of every task (mandatory)

A task is not done until **all** of these are in the same commit or PR as the code:

1. **Tick the task** in `docs/ROADMAP.md`: change `- [ ]` to `- [x]` and append ` — <date> <your name or agent> (#PR)`. If you only finished part, leave it unticked and add a sub-bullet saying what is left.
2. **Write a worklog entry**: a new file `docs/worklog/YYYY-MM-DD-<TASK-ID>-<short-slug>.md` using the template in `docs/worklog/_TEMPLATE.md`. One file per task, so parallel work never conflicts.
3. **Update `docs/PROGRESS.md`** only if the "Now", "Next" or "Blockers" lists changed. Keep it short; history belongs in the worklog.
4. **Add a line to `CHANGELOG.md`** under `## [Unreleased]` for anything a user, dealer or teammate would notice.
5. **Add a decision** to `docs/DECISIONS.md` if you chose between options, changed an interface, added a dependency or changed a prompt.
6. Run lint, type-check and tests, and paste the result in the worklog entry.

If you discover new work, add it to `docs/ROADMAP.md` as an unticked item with the next free ID in that section. Never delete someone else's item; mark it `~~struck~~` with a reason if it is no longer needed.

## 3. Repository map

```
agrodesk/
├── AGENTS.md              # this file (all agents)
├── CLAUDE.md              # points Claude Code here
├── GEMINI.md              # points Gemini CLI here
├── AGRODESK_PROJECT.md    # master brief
├── CHANGELOG.md
├── docs/
│   ├── ROADMAP.md         # v1 checklist with task IDs  ← tick here
│   ├── PROGRESS.md        # now / next / blockers
│   ├── DECISIONS.md       # architecture decision records
│   ├── worklog/           # one file per finished task
│   ├── design/            # HLD, LLD, security checklists, app flow
│   ├── eval/              # agent eval cases and results
│   └── runbooks/          # deploy, rollback, incidents
├── apps/
│   ├── api/               # FastAPI (Python 3.12)
│   ├── web/               # Next.js 15 PWA: farmer + dealer workspaces
│   ├── mobile/            # Expo React Native Android app: farmer + dealer
│   └── workers/           # Celery workers and beat
├── packages/
│   ├── core/              # tenancy, policies, config, feature flags
│   ├── agents/            # Riva, Munshi, Dada, Kisan Mitra: graphs, prompts, tools, guards
│   ├── channels/          # whatsapp/, voice/, sms/ adapters
│   ├── evals/             # eval harness
│   └── shared/            # TS: generated API client, i18n strings, tokens, validation
└── infra/                 # Terraform (AWS ap-south-1), CI
```

## 4. Stack (current, see DECISIONS for why)

| Layer | Choice |
|---|---|
| Auth | **Clerk**: Google, email and phone OTP sign-in. Role (farmer or dealer) chosen once after sign-up, stored in our DB, mirrored to Clerk public metadata by the API only |
| Web | Next.js 15, React 19, TypeScript strict, Tailwind, shadcn/ui, dark-first design system |
| Mobile | Expo (React Native), TypeScript, Expo Router, Clerk Expo SDK, EAS Build |
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Data | PostgreSQL 16 + pgvector, row-level security; Redis + Celery |
| Agents | LangGraph; Riva (leads), Munshi (owner), Dada (used stock), Kisan Mitra (farmer RAG + chat) |
| Voice | Sarvam STT/TTS (Marathi, Hindi) on Pipecat |
| Infra | AWS Mumbai: ECS Fargate, RDS, ElastiCache, S3, CloudFront, Secrets Manager; GitHub Actions |

## 5. Non-negotiable rules

1. Every tenant table has `dealer_id`; it comes from the authenticated session, **never** from the request body, the client or the Clerk token's metadata alone. RLS stays on.
2. Every new endpoint and agent tool gets a cross-tenant test (dealer A cannot read, update or delete dealer B's data).
3. Agents never promise price, discount, delivery date or subsidy eligibility. Guardrails are code and tested.
4. Contact people only with recorded consent; honour opt-outs immediately.
5. No real customer data in code, prompts, logs, fixtures or tests.
6. No secrets in the repo. Use env vars; keep `.env.example` current.
7. External services sit behind interfaces (LLM, embeddings, WhatsApp, SMS, telephony, STT/TTS, payments).
8. Migrations are reversible, human-reviewed and run on staging first. Agents never run migrations on production.
9. Prompts are versioned files; a prompt change needs an eval run and a DECISIONS entry.
10. Do not delete files or data without explicit human approval.
11. Product is all-India: no hard-coded state, district, brand or language. Use config and the LGD location tables.
12. UI text is never hard-coded: add it to the shared i18n catalogs (en, hi, mr at minimum).

## 6. Coding standards

- Python: type hints, `ruff` + `mypy` clean, services separate from routers, async where it helps.
- TypeScript: strict, no `any` without a comment, API client generated from OpenAPI (never hand-written fetch calls).
- Tests: pytest (fake LLM in unit tests), Vitest/Jest for components, Playwright (web) and Maestro (mobile) for key flows.
- Logs: structured JSON with `dealer_id` and `trace_id`; never log phone numbers, emails or message bodies.
- Commits and PRs: small, one ROADMAP task per PR where possible; title starts with the task ID, e.g. `AUTH-03: verify Clerk JWT in FastAPI`.

## 7. Working in a team with several agents

- **Claim before you start**: put your name after the task in `docs/ROADMAP.md` as `(in progress: <name>)` in a tiny PR or a direct commit to your branch, so two people don't do the same task.
- One branch per task: `<task-id>-<slug>`, e.g. `auth-03-clerk-jwt`.
- Pull and rebase on `main` before you start and before you open a PR.
- If you are blocked, write it under "Blockers" in `docs/PROGRESS.md` and stop; don't guess requirements.
- Never mark a task done because the code compiles. Done means the acceptance check in ROADMAP passes.

## 8. Definition of done (every PR)

- [ ] ROADMAP task ticked (or sub-bullet on what is left)
- [ ] Worklog entry added in `docs/worklog/`
- [ ] Tests added and passing; lint and type-check clean
- [ ] Cross-tenant test added if data is touched
- [ ] Agent change: eval run, no guardrail regressions
- [ ] UI change: works at 360x800 and in en, hi, mr
- [ ] No secrets or real data
- [ ] CHANGELOG / DECISIONS / PROGRESS updated where relevant
- [ ] A human reviewed the diff
