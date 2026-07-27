from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.ingestion.embeddings import EmbeddingClient
from app.ingestion.hashing import content_hash
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact

SOURCE_TYPE = "linear"


@dataclass(frozen=True)
class LinearIngestionResult:
    source_artifact_id: str
    doc_id: str
    changed: bool
    changed_chunk_ids: list[str] = field(default_factory=list)


def ingest_linear_issue(
    session: Session, payload: dict, *, embedding_client: EmbeddingClient | None = None
) -> LinearIngestionResult | None:
    """Upserts a Linear issue as a single-chunk doc under a per-team
    source_artifact, using the same content_hash idempotency as GitHub
    ingestion. The webhook payload already carries the full issue state,
    so there's no external API fetch - just normalize + upsert. Returns
    None if the payload doesn't look like an issue (defensive; the router
    already filters on event type/action before calling this)."""
    embedding_client = embedding_client or EmbeddingClient()
    data = payload.get("data") or {}
    identifier = data.get("identifier")
    if not identifier:
        return None

    team_key = identifier.split("-")[0]
    source_artifact = _upsert_source_artifact(
        session, external_id=team_key, uri=f"https://linear.app/team/{team_key}"
    )

    title = data.get("title") or identifier
    description = data.get("description") or ""
    content = f"# {identifier}: {title}\n\n{description}"
    file_hash = content_hash(content)
    path = f"linear/{identifier}.md"

    existing_doc = session.execute(
        select(Doc).where(Doc.source_artifact_id == source_artifact.id, Doc.path == path)
    ).scalar_one_or_none()
    if existing_doc is not None and existing_doc.content_hash == file_hash:
        return LinearIngestionResult(
            source_artifact_id=str(source_artifact.id),
            doc_id=str(existing_doc.id),
            changed=False,
        )

    doc = _upsert_doc(
        session, source_artifact=source_artifact, path=path, title=title, content_hash_value=file_hash
    )
    chunk_id = _upsert_chunk(session, doc=doc, content=content, embedding_client=embedding_client)

    source_artifact.last_ingested_at = datetime.now(UTC)
    session.commit()

    return LinearIngestionResult(
        source_artifact_id=str(source_artifact.id),
        doc_id=str(doc.id),
        changed=True,
        changed_chunk_ids=[chunk_id],
    )


def _upsert_source_artifact(session: Session, *, external_id: str, uri: str) -> SourceArtifact:
    stmt = (
        pg_insert(SourceArtifact)
        .values(source_type=SOURCE_TYPE, external_id=external_id, uri=uri, ref="HEAD")
        .on_conflict_do_update(
            index_elements=["source_type", "external_id"],
            set_={"uri": uri, "updated_at": datetime.now(UTC)},
        )
        .returning(SourceArtifact.id)
    )
    artifact_id = session.execute(stmt).scalar_one()
    session.commit()
    return session.get(SourceArtifact, artifact_id)  # type: ignore[return-value]


def _upsert_doc(
    session: Session, *, source_artifact: SourceArtifact, path: str, title: str, content_hash_value: str
) -> Doc:
    stmt = (
        pg_insert(Doc)
        .values(
            source_artifact_id=source_artifact.id,
            path=path,
            doc_type="markdown",
            language=None,
            title=title,
            content_hash=content_hash_value,
        )
        .on_conflict_do_update(
            index_elements=["source_artifact_id", "path"],
            set_={
                "title": title,
                "content_hash": content_hash_value,
                "updated_at": datetime.now(UTC),
            },
        )
        .returning(Doc.id)
    )
    doc_id = session.execute(stmt).scalar_one()
    session.commit()
    return session.get(Doc, doc_id)  # type: ignore[return-value]


def _upsert_chunk(
    session: Session, *, doc: Doc, content: str, embedding_client: EmbeddingClient
) -> str:
    chunk_hash = content_hash(content)
    embeddings = embedding_client.embed([content])
    embedding_vector = embeddings[0] if embeddings else None

    stmt = (
        pg_insert(DocChunk)
        .values(
            doc_id=doc.id,
            chunk_index=0,
            symbol_name=None,
            chunk_type="issue",
            content=content,
            content_hash=chunk_hash,
            embedding=embedding_vector,
            embedding_model=embedding_client.model if embedding_vector is not None else None,
        )
        .on_conflict_do_update(
            index_elements=["doc_id", "chunk_index"],
            set_={
                "content": content,
                "content_hash": chunk_hash,
                "embedding": embedding_vector,
                "embedding_model": embedding_client.model,
                "updated_at": datetime.now(UTC),
            },
        )
        .returning(DocChunk.id)
    )
    chunk_id = session.execute(stmt).scalar_one()
    session.commit()
    return str(chunk_id)
