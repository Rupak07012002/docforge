from __future__ import annotations

from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.ingestion.embeddings import EmbeddingClient
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact
from app.retrieval.schemas import Citation, SearchFilters, SearchResult

DEFAULT_LIMIT = 10
DEFAULT_CANDIDATE_K = 50
RRF_K = 60


def hybrid_search(
    session: Session,
    *,
    query_text: str,
    filters: SearchFilters | None = None,
    limit: int = DEFAULT_LIMIT,
    candidate_k: int = DEFAULT_CANDIDATE_K,
    embedding_client: EmbeddingClient | None = None,
) -> list[SearchResult]:
    """Combine pgvector cosine similarity and Postgres full-text search over
    doc_chunk via Reciprocal Rank Fusion, then attach source citations."""
    filters = filters or SearchFilters()
    embedding_client = embedding_client or EmbeddingClient()

    query_embedding = embedding_client.embed([query_text])[0] if query_text.strip() else None

    semantic_ranked = (
        _semantic_search(session, query_embedding, filters, candidate_k) if query_embedding else []
    )
    fulltext_ranked = _fulltext_search(session, query_text, filters, candidate_k)

    fused = _reciprocal_rank_fusion(semantic_ranked, fulltext_ranked)
    top_ids = [chunk_id for chunk_id, _score in fused[:limit]]
    if not top_ids:
        return []

    semantic_rank_by_id = {chunk_id: rank for rank, chunk_id in enumerate(semantic_ranked, start=1)}
    fulltext_rank_by_id = {chunk_id: rank for rank, chunk_id in enumerate(fulltext_ranked, start=1)}
    score_by_id = dict(fused)

    rows = _fetch_chunks(session, top_ids)

    results = [
        SearchResult(
            chunk_id=chunk.id,
            doc_id=doc.id,
            content=chunk.content,
            chunk_type=chunk.chunk_type,
            symbol_name=chunk.symbol_name,
            score=score_by_id[chunk.id],
            semantic_rank=semantic_rank_by_id.get(chunk.id),
            fulltext_rank=fulltext_rank_by_id.get(chunk.id),
            citation=Citation(
                source_uri=source.uri,
                doc_path=doc.path,
                symbol_name=chunk.symbol_name,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
            ),
        )
        for chunk, doc, source in rows
    ]
    results.sort(key=lambda r: top_ids.index(r.chunk_id))
    return results


def _apply_filters(stmt: Select, filters: SearchFilters) -> Select:
    if filters.source_artifact_id is not None:
        stmt = stmt.where(SourceArtifact.id == filters.source_artifact_id)
    if filters.doc_type is not None:
        stmt = stmt.where(Doc.doc_type == filters.doc_type)
    if filters.language is not None:
        stmt = stmt.where(Doc.language == filters.language)
    if filters.chunk_type is not None:
        stmt = stmt.where(DocChunk.chunk_type == filters.chunk_type)
    if filters.path_prefix is not None:
        stmt = stmt.where(Doc.path.like(f"{filters.path_prefix}%"))
    return stmt


def _semantic_search(
    session: Session, query_embedding: list[float], filters: SearchFilters, k: int
) -> list[UUID]:
    distance = DocChunk.embedding.cosine_distance(query_embedding)
    stmt = (
        select(DocChunk.id)
        .join(Doc, DocChunk.doc_id == Doc.id)
        .join(SourceArtifact, Doc.source_artifact_id == SourceArtifact.id)
        .where(DocChunk.embedding.is_not(None))
    )
    stmt = _apply_filters(stmt, filters).order_by(distance).limit(k)
    return [row[0] for row in session.execute(stmt).all()]


def _fulltext_search(session: Session, query_text: str, filters: SearchFilters, k: int) -> list[UUID]:
    tsquery = func.plainto_tsquery("english", query_text)
    rank = func.ts_rank(DocChunk.content_tsv, tsquery)
    stmt = (
        select(DocChunk.id)
        .join(Doc, DocChunk.doc_id == Doc.id)
        .join(SourceArtifact, Doc.source_artifact_id == SourceArtifact.id)
        .where(DocChunk.content_tsv.op("@@")(tsquery))
    )
    stmt = _apply_filters(stmt, filters).order_by(rank.desc()).limit(k)
    return [row[0] for row in session.execute(stmt).all()]


def _reciprocal_rank_fusion(
    *ranked_lists: list[UUID], rrf_k: int = RRF_K
) -> list[tuple[UUID, float]]:
    scores: dict[UUID, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


def _fetch_chunks(
    session: Session, chunk_ids: list[UUID]
) -> list[tuple[DocChunk, Doc, SourceArtifact]]:
    stmt = (
        select(DocChunk, Doc, SourceArtifact)
        .join(Doc, DocChunk.doc_id == Doc.id)
        .join(SourceArtifact, Doc.source_artifact_id == SourceArtifact.id)
        .where(DocChunk.id.in_(chunk_ids))
    )
    return list(session.execute(stmt).all())
