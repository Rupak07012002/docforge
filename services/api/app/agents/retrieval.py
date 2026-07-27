from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.ingestion.embeddings import EmbeddingClient
from app.retrieval.schemas import SearchFilters
from app.retrieval.search import hybrid_search

DEFAULT_CONTEXT_K = 10


def retrieve_context(
    session: Session,
    *,
    query_text: str,
    source_artifact_id: UUID | None = None,
    embedding_client: EmbeddingClient | None = None,
    k: int = DEFAULT_CONTEXT_K,
) -> list[dict]:
    """Fetches source material for a graph via hybrid search, returning
    plain dicts (str ids) ready to drop into a prompt or checkpointed
    state."""
    filters = SearchFilters(source_artifact_id=source_artifact_id)
    results = hybrid_search(
        session,
        query_text=query_text,
        filters=filters,
        limit=k,
        embedding_client=embedding_client,
    )
    return [
        {
            "chunk_id": str(r.chunk_id),
            "doc_path": r.citation.doc_path,
            "symbol_name": r.symbol_name,
            "chunk_type": r.chunk_type,
            "content": r.content,
            "start_line": r.citation.start_line,
            "end_line": r.citation.end_line,
        }
        for r in results
    ]
