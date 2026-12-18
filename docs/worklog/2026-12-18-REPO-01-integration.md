# REPO-01: Integrate dealer features and recover outstanding source

- **Date:** 2026-12-18
- **Who:** Codex
- **Branch / PR:** `codex/repo-01-integration` / [draft PR #14](https://github.com/Agrodesk-AI/Agrodesk-v1.0/pull/14)
- **Status:** partly done

## What was done

- Merged the local dealer branch at `82997e5` into the integration branch based on `main` at `5bc3845`.
- Reviewed `local-docs-edits` at `8b90ae5` and integrated the compatible agent, provider, media labels, inbox, and eval changes. The stash also holds scratch scripts, logs, caches, a source workbook, and local configuration. Those files remain in the stash.
- Kept the partial Clerk implementation for AUTH-03–AUTH-07. It uses an API secret as a verifier and reads role and tenant claims from the token. Left the incomplete media-download and overdue-reminder prototypes in the stash. The existing dues follow-up workflow remains in use.
- Preserved the published dealer migration IDs and assigned `0024` and `0025` to the stash migrations. Required a configured signing secret for Gupshup inbound webhooks and recorded consent for the new automated customer handoff acknowledgements.

## Files changed (main ones)

- `apps/api/alembic/versions/`, `apps/api/app/agent/`, `apps/api/app/routers/`, `apps/web/src/app/(app)/inbox/`, `packages/llm/`, `packages/channels/whatsapp/`, and `docs/eval/`.

## Decisions made

- See the REPO-01 entry in `docs/DECISIONS.md` for the migration chain, provider configuration, and integration scope.

## Tests run and results

- Full API suite: 319 passed, including HTTP tenant isolation for agent statistics and consent-gated handoffs. After redacting upstream provider error bodies, 36 mocked provider tests passed.
- Ruff lint and API formatting passed. Web TypeScript passed.
- PostgreSQL 16 with pgvector upgraded from a fresh database to `0025`, downgraded to `0019`, then upgraded again. The API tests used the non-superuser application role.
- The fake-provider eval passed 21/21 guardrail cases. The full fake-model run scored 21/35. A live-model run is pending.
- Mypy reported 151 errors in the integration tree, compared with 115 on `main` under the same command. Web lint prompts to configure ESLint. Both checks need work before this draft is merge-ready.
- Staging and the 360×800 UI pass in en, hi, and mr are pending.

## Left to do / follow-ups

- Human review, sandbox-provider verification, and staging migration before merging REPO-01. Live provider selection and language benchmarks are tracked by AGT-01, KM-01, and WA-01.
- Complete the Clerk integration under AUTH-03–AUTH-07, inbound media downloads under DWEB-08, and review the overdue-reminder prototype under DWEB-09.

## Notes for the next person or agent

- The master brief `AGRODESK_PROJECT.md` was absent from the available checkouts.

- Compare any remaining prototype against the original stash without popping it. Review any environment that previously tested the stash-specific revisions named `0020` or `0021` before running migrations. Resolve the recorded revision against the schema and deployment history first.
- Dealer checkout also has a whitespace-only tracked edit and local artifacts outside the stash. The original checkout and stash are available for follow-up.
