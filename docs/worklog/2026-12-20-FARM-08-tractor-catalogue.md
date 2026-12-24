# FARM-08 — Farmer tractor catalogue

- **Date** 2026-12-20
- **Who** Codex
- **Branch** `codex/farm-08-tractor-catalogue`
- **Status** verified locally, pending review

## What was done

- The farmer home opens a searchable tractor catalogue. Results show horsepower and drivetrain where available. Links open the public dealer used-tractor browse page and the existing consented dealer contact flow.
- The farmer-only catalogue endpoint returns shared model specs using the existing farmer session. Dealer prices and offers are excluded. The web response contract is generated from FastAPI OpenAPI.

## Verification

- Seven PostgreSQL-backed API tests passed under the restricted app role. These covered farmer access, the response allowlist, dealer overlay isolation and existing Kisan Mitra lookup.
- Three 360 × 800 Playwright tests passed with mocked API responses in English, Hindi and Marathi. They covered home navigation, search, empty results, failure recovery and dealer link targets.
- Python Ruff, scoped mypy, web TypeScript, scoped ESLint and the OpenAPI contract regeneration check passed.

## Follow-up

- Human review and merge.
