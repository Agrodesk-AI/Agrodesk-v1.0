# DWEB-04 — Signed S3 media

- **Date:** 2026-12-19
- **Who:** Codex
- **Branch / PR:** `codex/dweb-04-s3-media`
- **Status:** implemented and verified locally, pending human review and staging rollout

## What was done

- Added authenticated direct upload preparation and completion for stock and inbox photos.
- Kept incoming objects private through image validation and EXIF removal.
- Added revision 0031 to permit image outbox items and refreshed outbound URLs using retained object keys.

## Tests run and results

- PostgreSQL upgrade to 0031, downgrade to 0030, and re-upgrade passed on the disposable database.
- 27 focused tests passed, including both Moto paths, cross-tenant rejection, sanitized reads, and retry behavior.
- Ruff, TypeScript and targeted mypy for the upload modules passed. A wider mypy check still reports five issues in existing stock and inbox handlers.

## Left to do / follow-ups

- Human review, staging deployment, and browser-to-S3 verification with the deployed bucket configuration.
