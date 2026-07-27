from __future__ import annotations

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool

from app.core.config import settings

_CONNECTION_KWARGS = {"autocommit": True, "prepare_threshold": 0}


def _to_psycopg_dsn(database_url: str) -> str:
    return database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def build_checkpointer(database_url: str | None = None) -> PostgresSaver:
    """Builds a Postgres-backed LangGraph checkpointer so agent runs are
    durable and resumable/inspectable. Owns its own connection pool; callers
    that build one at startup should keep it around for the process
    lifetime rather than rebuilding per-request. .setup() is idempotent —
    LangGraph manages its own checkpoint tables, separate from the
    Alembic-managed app schema."""
    dsn = _to_psycopg_dsn(database_url or settings.database_url)
    pool = ConnectionPool(conninfo=dsn, max_size=10, kwargs=_CONNECTION_KWARGS)
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()
    return checkpointer


_default_checkpointer: PostgresSaver | None = None


def get_default_checkpointer() -> PostgresSaver:
    global _default_checkpointer
    if _default_checkpointer is None:
        _default_checkpointer = build_checkpointer()
    return _default_checkpointer
