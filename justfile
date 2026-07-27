set dotenv-load := true

api_dir := "services/api"

# Show available recipes
default:
    @just --list

# Install all JS and Python dependencies
install:
    pnpm install
    cd {{api_dir}} && uv sync

# Bring up infra (Postgres, Redis, Langfuse) and run web + api + worker in dev mode
# --pool=solo: Celery's default worker pool uses fork(), and on macOS,
# several things this app touches (network/SSL calls, native libraries
# like tree-sitter's grammars) aren't safe to use in a freshly-forked
# process - the worker segfaults (signal 11) the first time it hits one.
# solo runs the worker in a single process with no forking at all, which
# sidesteps the whole class of crash. Trade-off: tasks run one at a time
# instead of in parallel - a non-issue for local dev. Production (see
# charts/docforge-worker) runs on Linux, where this doesn't apply, so it
# keeps the default (prefork, concurrent) pool.
dev:
    #!/usr/bin/env bash
    set -euo pipefail
    docker compose up -d
    trap 'kill 0' EXIT
    (cd {{api_dir}} && uv run uvicorn app.main:app --reload --port "${API_PORT:-8000}") &
    (cd {{api_dir}} && uv run celery -A app.worker.celery_app worker --loglevel=info --pool=solo) &
    pnpm --filter web dev &
    wait

# Run the Celery ingestion worker on its own
worker:
    cd {{api_dir}} && uv run celery -A app.worker.celery_app worker --loglevel=info --pool=solo

# Run web (turbo) and api (pytest) test suites
test:
    pnpm test
    cd {{api_dir}} && uv run pytest

# Lint/typecheck web (eslint + tsc) and api (ruff + pyright)
lint:
    pnpm lint
    pnpm typecheck
    cd {{api_dir}} && uv run ruff check .
    cd {{api_dir}} && uv run pyright

# Apply Alembic migrations to the app Postgres database
migrate:
    cd {{api_dir}} && uv run alembic upgrade head

# Evaluate hybrid retrieval quality against the hand-labeled golden set
# (ingests a fresh copy of the canonical eval fixture corpus first)
eval:
    cd {{api_dir}} && uv run python -m app.evaluation.retrieval_eval

# Generate a new Alembic migration from model changes
migrate-new message:
    cd {{api_dir}} && uv run alembic revision --autogenerate -m "{{message}}"

# Start infra only (Postgres, Redis, Langfuse)
up:
    docker compose up -d

# Stop infra
down:
    docker compose down

# Tail infra logs
logs:
    docker compose logs -f
