from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.ingestion.chunking.code import chunk_code
from app.ingestion.chunking.markdown import chunk_markdown
from app.ingestion.connectors.github import GitHubConnector, RepoFile
from app.ingestion.embeddings import EmbeddingClient
from app.ingestion.hashing import content_hash
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact

logger = logging.getLogger("docforge.ingestion")


@dataclass(frozen=True)
class NormalizedChunk:
    symbol_name: str | None
    chunk_type: str
    content: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class IngestionResult:
    source_artifact_id: str
    docs_seen: int
    docs_changed: int
    chunks_upserted: int
    chunks_embedded: int
    # ids of doc_chunk rows that were actually inserted/updated this run -
    # what webhook-triggered drift detection fans out over.
    changed_chunk_ids: list[str] = field(default_factory=list)


def ingest_github_repo(
    session: Session,
    *,
    repo_url: str,
    ref: str = "HEAD",
    github_token: str | None = None,
    embedding_client: EmbeddingClient | None = None,
    connector: GitHubConnector | None = None,
) -> IngestionResult:
    connector = connector or GitHubConnector(github_token=github_token)
    embedding_client = embedding_client or EmbeddingClient()
    external_id = _external_id_from_url(repo_url)

    source_artifact = _upsert_source_artifact(session, external_id=external_id, uri=repo_url, ref=ref)

    repo_dir = connector.clone(repo_url, ref=ref)
    try:
        docs_seen = 0
        docs_changed = 0
        chunks_upserted = 0
        chunks_embedded = 0
        changed_chunk_ids: list[str] = []

        for repo_file in connector.iter_files(repo_dir):
            docs_seen += 1
            changed, stats = _ingest_file(
                session,
                source_artifact=source_artifact,
                repo_file=repo_file,
                embedding_client=embedding_client,
            )
            if changed:
                docs_changed += 1
            chunks_upserted += stats["upserted"]
            chunks_embedded += stats["embedded"]
            changed_chunk_ids.extend(stats["chunk_ids"])

        source_artifact.last_ingested_at = datetime.now(UTC)
        session.commit()

        logger.info(
            "ingested %s: docs_seen=%d docs_changed=%d chunks_upserted=%d chunks_embedded=%d",
            repo_url,
            docs_seen,
            docs_changed,
            chunks_upserted,
            chunks_embedded,
        )

        return IngestionResult(
            source_artifact_id=str(source_artifact.id),
            docs_seen=docs_seen,
            docs_changed=docs_changed,
            chunks_upserted=chunks_upserted,
            chunks_embedded=chunks_embedded,
            changed_chunk_ids=changed_chunk_ids,
        )
    finally:
        shutil.rmtree(repo_dir, ignore_errors=True)


def _external_id_from_url(repo_url: str) -> str:
    cleaned = repo_url.rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[: -len(".git")]
    parts = cleaned.split("/")
    return "/".join(parts[-2:]) if len(parts) >= 2 else cleaned


def _upsert_source_artifact(session: Session, *, external_id: str, uri: str, ref: str) -> SourceArtifact:
    stmt = (
        pg_insert(SourceArtifact)
        .values(source_type="github", external_id=external_id, uri=uri, ref=ref)
        .on_conflict_do_update(
            index_elements=["source_type", "external_id"],
            set_={"uri": uri, "ref": ref, "updated_at": func.now()},
        )
        .returning(SourceArtifact.id)
    )
    artifact_id = session.execute(stmt).scalar_one()
    session.commit()
    return session.get(SourceArtifact, artifact_id)  # type: ignore[return-value]


def _ingest_file(
    session: Session,
    *,
    source_artifact: SourceArtifact,
    repo_file: RepoFile,
    embedding_client: EmbeddingClient,
) -> tuple[bool, dict[str, int]]:
    file_hash = content_hash(repo_file.content)

    existing_doc = session.execute(
        select(Doc).where(Doc.source_artifact_id == source_artifact.id, Doc.path == repo_file.path)
    ).scalar_one_or_none()

    if existing_doc is not None and existing_doc.content_hash == file_hash:
        return False, {"upserted": 0, "embedded": 0, "chunk_ids": []}

    doc = _upsert_doc(session, source_artifact=source_artifact, repo_file=repo_file, file_hash=file_hash)

    if repo_file.doc_type == "code":
        raw_chunks = chunk_code(repo_file.content, repo_file.language)
        chunk_records = [
            NormalizedChunk(c.symbol_name, c.chunk_type, c.content, c.start_line, c.end_line)
            for c in raw_chunks
        ]
    else:
        raw_chunks = chunk_markdown(repo_file.content)
        chunk_records = [
            NormalizedChunk(c.title, "section", c.content, c.start_line, c.end_line) for c in raw_chunks
        ]

    stats = _upsert_chunks(session, doc=doc, chunk_records=chunk_records, embedding_client=embedding_client)
    session.commit()
    return True, stats


def _upsert_doc(
    session: Session, *, source_artifact: SourceArtifact, repo_file: RepoFile, file_hash: str
) -> Doc:
    title = repo_file.path.rsplit("/", 1)[-1]
    stmt = (
        pg_insert(Doc)
        .values(
            source_artifact_id=source_artifact.id,
            path=repo_file.path,
            doc_type=repo_file.doc_type,
            language=repo_file.language,
            title=title,
            content_hash=file_hash,
        )
        .on_conflict_do_update(
            index_elements=["source_artifact_id", "path"],
            set_={
                "doc_type": repo_file.doc_type,
                "language": repo_file.language,
                "title": title,
                "content_hash": file_hash,
                "updated_at": func.now(),
            },
        )
        .returning(Doc.id)
    )
    doc_id = session.execute(stmt).scalar_one()
    return session.get(Doc, doc_id)  # type: ignore[return-value]


def _upsert_chunks(
    session: Session,
    *,
    doc: Doc,
    chunk_records: list[NormalizedChunk],
    embedding_client: EmbeddingClient,
) -> dict[str, int]:
    existing = {
        row.chunk_index: row
        for row in session.execute(select(DocChunk).where(DocChunk.doc_id == doc.id)).scalars()
    }

    hashes = [content_hash(chunk.content) for chunk in chunk_records]

    to_embed_idx = [
        idx
        for idx, h in enumerate(hashes)
        if (existing.get(idx) is None or existing[idx].content_hash != h)
        # OpenAI's embeddings API rejects empty strings outright, and a
        # whitespace-only chunk (e.g. a markdown heading with no body text
        # before the next heading) has no semantic content to embed anyway.
        and chunk_records[idx].content.strip()
    ]
    to_embed_text = [chunk_records[idx].content for idx in to_embed_idx]

    embeddings = embedding_client.embed(to_embed_text) if to_embed_text else []
    embedding_by_idx = dict(zip(to_embed_idx, embeddings, strict=True))

    upserted = 0
    changed_chunk_ids: list[str] = []
    seen_indices: set[int] = set()
    for idx, chunk in enumerate(chunk_records):
        seen_indices.add(idx)
        h = hashes[idx]
        prior = existing.get(idx)
        if prior is not None and prior.content_hash == h:
            continue

        embedding_vector = embedding_by_idx.get(idx)
        stmt = (
            pg_insert(DocChunk)
            .values(
                doc_id=doc.id,
                chunk_index=idx,
                symbol_name=chunk.symbol_name,
                chunk_type=chunk.chunk_type,
                content=chunk.content,
                content_hash=h,
                start_line=chunk.start_line,
                end_line=chunk.end_line,
                embedding=embedding_vector,
                embedding_model=embedding_client.model if embedding_vector is not None else None,
            )
            .on_conflict_do_update(
                index_elements=["doc_id", "chunk_index"],
                set_={
                    "symbol_name": chunk.symbol_name,
                    "chunk_type": chunk.chunk_type,
                    "content": chunk.content,
                    "content_hash": h,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "embedding": embedding_vector,
                    "embedding_model": embedding_client.model,
                    "updated_at": func.now(),
                },
            )
            .returning(DocChunk.id)
        )
        chunk_id = session.execute(stmt).scalar_one()
        changed_chunk_ids.append(str(chunk_id))
        upserted += 1

    stale_ids = [row.id for idx, row in existing.items() if idx not in seen_indices]
    if stale_ids:
        session.execute(delete(DocChunk).where(DocChunk.id.in_(stale_ids)))

    return {"upserted": upserted, "embedded": len(to_embed_idx), "chunk_ids": changed_chunk_ids}
