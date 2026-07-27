from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.llm import LLMClient
from app.db.session import SessionLocal
from app.ingestion.embeddings import EmbeddingClient


@dataclass
class AgentDeps:
    """Dependencies every agent graph closes over. Node functions open a
    short-lived session per invocation via session_factory rather than
    carrying a live Session in graph state — state must survive a process
    restart via the Postgres checkpointer, and a DB connection can't."""

    session_factory: Callable[[], Session] = field(default=SessionLocal)
    llm_client: LLMClient = field(default_factory=LLMClient)
    embedding_client: EmbeddingClient = field(default_factory=EmbeddingClient)
