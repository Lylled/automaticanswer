.PHONY: check lint typecheck test db-up db-down migrate run corpus-properties corpus-texts

# The db-test service from compose.yaml. Its password is not a secret: the server only
# holds throwaway test data in memory. Override by setting the variable yourself.
TEST_ADMIN_DATABASE_URL ?= postgresql://postgres:postgres@localhost:5433/postgres

check: lint typecheck test

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run mypy

test:
	TEST_ADMIN_DATABASE_URL=$(TEST_ADMIN_DATABASE_URL) uv run pytest --cov --cov-report=term-missing

db-up:
	docker compose up -d --wait db db-test

db-down:
	docker compose down

migrate:
	uv run --env-file .env python -m guest_rag.db.migrate

run:
	uv run --env-file .env uvicorn guest_rag.api:app_from_env --factory --reload

# Draws the generated properties of corpus/ again. Free and always gives the same result.
corpus-properties:
	uv run python -m guest_rag.corpus.properties

# Writes the missing and outdated texts with a language model. COSTS MONEY without --dry-run.
# Example: make corpus-texts ARGS="--model claude-sonnet-5-5 --dry-run"
corpus-texts:
	uv run --env-file .env python -m guest_rag.corpus.texts $(ARGS)
