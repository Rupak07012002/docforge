# syntax=docker/dockerfile:1
#
# One image, two roles: the FastAPI process (default CMD) and the Celery
# worker (charts/docforge-worker overrides `command`/`args` to run
# `celery -A app.worker.celery_app worker` against this same image) - same
# code, same deps, just a different entrypoint.
#
# Build context is this directory (services/api):
#   docker build -t docforge-api:latest services/api
#
# Requires a committed uv.lock (`uv lock` from services/api) for
# reproducible, `--frozen` builds.

FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /uvx /usr/local/bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Dependencies first - separate, cache-friendly layer that only busts when
# pyproject.toml/uv.lock change, not on every code edit.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./alembic.ini
COPY scripts ./scripts
COPY eval ./eval
COPY promptfoo ./promptfoo

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev


FROM python:3.13-slim AS runtime

RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 docforge \
    && useradd --system --uid 10001 --gid docforge --create-home docforge

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --from=base --chown=docforge:docforge /app /app

USER docforge

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
