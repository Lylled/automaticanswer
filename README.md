# guest-rag

[![CI](https://github.com/Lylled/automaticanswer/actions/workflows/ci.yml/badge.svg)](https://github.com/Lylled/automaticanswer/actions/workflows/ci.yml)

A retrieval-augmented generation (RAG) platform that drafts answers to accommodation guests'
messages for several companies, with each company's data kept apart in one shared PostgreSQL
database. It is a portfolio project. The aim is to measure retrieval quality and improve it
based on the measurements, and to handle security, testing and tenant isolation properly.

**Status:** phase 1 of 8 is done and phase 2 (the data set) is being reviewed. The project
skeleton, database, migrations, tenant isolation and data set exist; search, answers and the user
interface do not exist yet. The full plan is in
[the design document](docs/superpowers/specs/2026-12-09-rag-alusta-design.md) (in Finnish), and
the reasons behind the main choices are in [DECISIONS.md](DECISIONS.md).

## Requirements

- [Docker](https://docs.docker.com/get-docker/) with Docker Compose
- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 if needed)

## Getting started

```bash
cp .env.example .env      # then change the passwords in .env
uv sync
make db-up                # starts PostgreSQL + pgvector (dev on 5432, tests on 5433)
make migrate              # creates the schema and sets the app_user password
make run                  # starts the API on http://localhost:8000
curl localhost:8000/health
```

`/health` returns `{"status": "ok", "database": "ok"}`, or HTTP 503 with
`{"status": "degraded", "database": "unavailable"}` when the database does not answer.

## Checks

```bash
make check                # ruff, mypy (strict) and pytest with coverage; needs make db-up
```

Tests that need PostgreSQL are marked `db`. Run without `TEST_ADMIN_DATABASE_URL`, they are
skipped with a message saying so. In CI they fail instead, so they can never be skipped without
anyone noticing. CI runs the same checks on every push and pull request.

## Architecture

- `src/guest_rag/`: the Python package.
  - `config.py` reads settings from environment variables.
  - `api.py` holds the FastAPI app, built by a factory so that importing it has no side effects.
  - `db/migrate.py` is the migration runner, and `db/tenant.py` opens tenant-scoped transactions.
- `migrations/`: numbered SQL files. Each one runs in its own transaction together with its
  bookkeeping row, under an advisory lock, so a failed migration leaves nothing behind and two
  runs at once are safe. Applied migrations are never edited; changes go in a new file.
- Three database roles:
  - the superuser runs the migrations;
  - `guest_rag_owner` owns the tables;
  - `app_user` is what the application connects as. It owns nothing and cannot bypass row-level
    security.
- Tenant isolation uses PostgreSQL row-level security (RLS). Every table with a `company_id`
  column has RLS enabled and forced, with a policy that compares each row with the company set
  for the current transaction (`set_config('app.company_id', ..., true)`). Queries without a
  company see no rows, and writes for another company are rejected. Guard tests fail if a new
  tenant table lacks RLS or a proper policy, or if a view or function could run with rights that
  bypass RLS.

## Data set

`corpus/` holds invented data in Finnish: three companies (cottages, city apartments, a ski
resort) with 20 properties each.

- `yritys.yaml` has a company's common rules, and `kohteet/*.yaml` the details and exceptions of
  each property. A property's rule for a topic replaces the company's rule for that topic. Twelve
  properties are written by hand; the rest are drawn at random with a fixed seed.
- `tekstit/` has the same facts as 63 texts for guests, written once by Claude Sonnet 5.5. Each
  file starts with the model and a hash of its source data.
- A text is accepted only if a deterministic check finds every fact in it and no unexplained
  numbers. CI checks all texts on every change, so changing the YAML without writing the text
  again fails the build.

```bash
make corpus-properties                                            # draws the properties, free
make corpus-texts ARGS="--model claude-sonnet-5-5 --dry-run"      # lists texts to write, free
make corpus-texts ARGS="--model claude-sonnet-5-5"                # writes them, COSTS MONEY
```

## Known limitations

- The check of the texts does not understand Finnish. It cannot see invented details without
  numbers (such as a fireplace), most contradictions, numbers written as words, or two values of
  the same kind that have swapped places. A person has to read the texts for those.
- No search, answer drafting or user interface yet. They come in phases 3 to 8.
- RLS guards against application code that forgets a filter. It does not guard against SQL
  injection: code running as `app_user` could change the company setting itself. The first line
  of defence is that every query is parameterised, which the type checker enforces.
- Tables are shared, so global counts leak: ids come from shared sequences, and planner
  statistics show total row counts.
- If setting the `app_user` password fails, the PostgreSQL server log may contain the statement
  with the password in plain text.
- The earlier single-company version lives in git history (commit `359335e`, to be tagged
  `legacy-v0`). Its embedding model comparison is recorded in DECISIONS.md.
