# GitHub Copilot instructions

The canonical rules for this repository are in [`../AGENTS.md`](../AGENTS.md). Read it in full before changing anything; it covers the session start checklist, the end-of-task checklist, the repository map, the stack, the non-negotiable rules and the coding standards.

Quick reminders:

- Start every session by reading `AGENTS.md` section 1 (`docs/PROGRESS.md`, `docs/ROADMAP.md`, `docs/DECISIONS.md`, the newest files in `docs/worklog/`).
- Claim a ROADMAP task before starting (`(in progress: <name>)`), one branch per task: `<task-id>-<slug>`.
- Finish a task in the same PR: tick or annotate the ROADMAP line, add a `docs/worklog/` entry, update `CHANGELOG.md`, add a `docs/DECISIONS.md` entry when a choice was made, and run lint, type-check and tests.
- Never take `dealer_id` from a request body, client or model output; never promise price, discount, delivery date or subsidy eligibility; contact people only with recorded consent; never commit secrets or real customer data; never hard-code UI text (add en, hi, mr to the shared catalogs).
- Do not delete files or data without explicit human approval.
