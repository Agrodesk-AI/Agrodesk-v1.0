.PHONY: up down db-roles migrate migrate-test test lint typecheck fmt eval

DB_HOST ?= localhost
DB_PORT ?= 5433
# Owner role (superuser) — DDL/migrations only.
OWNER_DB ?= postgresql+asyncpg://agrodesk:agrodesk@$(DB_HOST):$(DB_PORT)
# App role (NOSUPERUSER NOBYPASSRLS) — API, workers, tests. RLS only holds for this role.
APP_DB ?= postgresql+asyncpg://agrodesk_app:agrodesk_app@$(DB_HOST):$(DB_PORT)
# Optional pytest file list, e.g. TEST_FILES="tests/test_cross_tenant_isolation.py".
TEST_FILES ?=

up:
	docker compose up -d
down:
	docker compose down
# Create/refresh the agrodesk_app role + grants on an existing volume (new volumes get it on init).
db-roles:
	docker compose exec -T db bash -s < infra/postgres/initdb/10-app-role.sh
migrate:
	cd apps/api && MIGRATIONS_DATABASE_URL=$(OWNER_DB)/agrodesk alembic upgrade head
migrate-test:
	cd apps/api && MIGRATIONS_DATABASE_URL=$(OWNER_DB)/agrodesk_test alembic upgrade head
# Tests always connect as the app role; a superuser would silently skip RLS.
test:
	cd apps/api && TEST_DATABASE_URL=$(APP_DB)/agrodesk_test python -m pytest -q $(TEST_FILES)
lint:
	cd apps/api && ruff check . && ruff format --check .
# Type-check the modules that are clean today; see REPO-09 for the full-tree rollout.
typecheck:
	cd apps/api && python -m mypy app/models app/schemas app/data
fmt:
	cd apps/api && ruff check --fix . && ruff format .
# Score Mitra against the golden conversations in docs/eval (needs a real LLM in .env).
eval:
	python -m scripts.eval_mitra --cases docs/eval
