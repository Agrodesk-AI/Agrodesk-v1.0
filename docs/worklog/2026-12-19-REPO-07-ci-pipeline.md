# REPO-07: CI runs lint, type-check, tests and evals on every PR

- **Date:** 2026-12-19
- **Who:** OpenCode
- **Branch / PR:** `repo-07-ci-pipeline` / #15 — merged 2026-12-20; CI green (`api` 3m1s, `web` 26s) and on #16/#17 afterwards
- **Status:** done — merged to `main`; CI runs on every PR

## What was done

- Replaced the API-only workflow with two jobs in `.github/workflows/ci.yml`.
  - `api`: pgvector Postgres 16 and Redis service containers, the repository's least-privilege `agrodesk_app` role setup via `infra/postgres/initdb/10-app-role.sh`, test-database migrations, `make lint`, `make typecheck`, the full pytest suite, an explicit cross-tenant isolation run, and the offline `scripts.eval_mitra --fake --min-pass-rate 0` smoke check.
  - `web`: Node 22, `npm ci`, and `npm run typecheck`.
- Parameterized the Makefile database URLs with `DB_HOST`/`DB_PORT` (defaults unchanged at `localhost:5433`), added `TEST_FILES` for targeted pytest runs, and added `make typecheck`.
- Restored the lint baseline broken by recent merges: removed unused imports in `app/models/subsidy.py`, fixed import ordering in `app/services/rental_service.py`, formatted `app/data/tractor_catalogue.py`, wrapped one long docstring line, and exempted seed prose in `app/data/subsidy_schemes.py` from E501.
- Fixed the stale assertion in `apps/api/tests/test_agent_eval.py` that expected the old `riva-strong` alias instead of `settings.agent_model_strong`.

## Files changed (main ones)

- `.github/workflows/ci.yml`
- `Makefile`
- `apps/api/pyproject.toml`
- `apps/api/app/models/subsidy.py`
- `apps/api/app/services/rental_service.py`
- `apps/api/app/data/tractor_catalogue.py`
- `apps/api/tests/test_agent_eval.py`
- `docs/ROADMAP.md`, `docs/DECISIONS.md`, `docs/worklog/2026-12-19-REPO-07-ci-pipeline.md`, `CHANGELOG.md`

## Decisions made

- Type-checking starts as a ratchet on the currently clean modules (`app/models`, `app/schemas`, `app/data`) plus web `tsc --noEmit`; full-tree mypy cleanup is tracked as REPO-09 instead of being hidden behind a warning.
- CI runs only the offline eval-harness smoke until a live LLM provider is chosen and wired (AGT-01/AGT-02); the live-provider eval gate is REPO-11.
- Web lint is not gated yet because `apps/web` still has no ESLint 9 flat config; tracked as REPO-10.
- Seed prose file `app/data/subsidy_schemes.py` is exempt from E501 rather than wrapped.

## Tests run and results

```
cd apps/api && python -m ruff check .                  -> All checks passed!
cd apps/api && python -m ruff format --check .         -> 253 files already formatted
cd apps/api && python -m mypy app/models app/schemas app/data -> Success: no issues found in 66 source files
cd apps/api && python -m pytest tests/test_agent_eval.py -q   -> 13 passed
python -m scripts.eval_mitra --cases docs/eval --fake --min-pass-rate 0 -> exit 0 (21/35 heuristic cases; smoke only)
cd apps/web && npx tsc --noEmit                        -> exit 0
YAML parse of .github/workflows/ci.yml                 -> valid, jobs: api, web
GitHub Actions run 50516262185 on PR #15:
  api -> pass in 3m1s (role setup, migrations, lint, typecheck, full pytest suite, cross-tenant run, eval smoke)
  web -> pass in 26s  (npm ci, typecheck)
```

- Before pushing, the full pytest suite could not run on the author's Windows machine (Docker daemon stopped; local Postgres on 5433 rejected the app-role credentials). The first GitHub Actions run executed migrations and the DB-backed suite from a clean service container and passed.

## Left to do / follow-ups

- Merged to `main` via #15 on 2026-12-20.
- REPO-09: clear remaining mypy errors and widen `make typecheck` to the whole tree.
- REPO-10: add ESLint 9 flat config to `apps/web` and run `npm run lint` in CI.
- REPO-11: gate PRs on live-provider agent evals after AGT-01/AGT-02.
- Local dev DB note: `.env` points to port 5434 while the Makefile defaults to 5433; align before relying on `make test` locally.
