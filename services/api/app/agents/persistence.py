from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.agents.schemas import DraftSection
from app.ingestion.hashing import content_hash
from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.source_artifact import SourceArtifact

AGENT_SOURCE_TYPE = "generated"
AGENT_WORKSPACE_EXTERNAL_ID = "agent-workspace"


def get_or_create_agent_workspace(session: Session) -> SourceArtifact:
    """Every agent-drafted doc lives under this one synthetic source_artifact
    so citation_edge rows have a real doc_chunk to point *from*, without
    ever touching the docs/chunks that came from real ingestion."""
    stmt = (
        pg_insert(SourceArtifact)
        .values(
            source_type=AGENT_SOURCE_TYPE,
            external_id=AGENT_WORKSPACE_EXTERNAL_ID,
            uri="docforge://agent-workspace",
            ref="HEAD",
        )
        .on_conflict_do_update(
            index_elements=["source_type", "external_id"],
            set_={"updated_at": datetime.now(UTC)},
        )
        .returning(SourceArtifact.id)
    )
    workspace_id = session.execute(stmt).scalar_one()
    session.commit()
    return session.get(SourceArtifact, workspace_id)  # type: ignore[return-value]


def persist_draft_doc(
    session: Session,
    *,
    path: str,
    title: str,
    doc_type: str,
    sections: list[DraftSection],
) -> Doc:
    """Upserts a draft doc + one doc_chunk per section under the agent
    workspace, and attaches a citation_edge (source = this section's chunk,
    target = each cited source chunk) for every claim's citations, merging
    claims that cite the same source into one edge's `meta.claims`.

    Sections are persisted even when a claim has no citation — the eval
    gate is what rejects that, not persistence, so reviewers can see
    exactly what was generated and why it failed. Chunks aren't embedded
    here; that happens if/when a draft is approved and published.
    """
    workspace = get_or_create_agent_workspace(session)

    full_content = "\n\n".join(s.content for s in sections)
    doc_hash = content_hash(full_content)

    doc_stmt = (
        pg_insert(Doc)
        .values(
            source_artifact_id=workspace.id,
            path=path,
            doc_type=doc_type,
            language=None,
            title=title,
            content_hash=doc_hash,
        )
        .on_conflict_do_update(
            index_elements=["source_artifact_id", "path"],
            set_={
                "doc_type": doc_type,
                "title": title,
                "content_hash": doc_hash,
                "updated_at": datetime.now(UTC),
            },
        )
        .returning(Doc.id)
    )
    doc_id = session.execute(doc_stmt).scalar_one()
    session.commit()
    doc = session.get(Doc, doc_id)
    assert doc is not None

    # Drafts are regenerated in full each run, not incrementally patched
    # like ingestion — replace this doc's chunks + edges wholesale.
    session.execute(
        delete(CitationEdge).where(
            CitationEdge.source_chunk_id.in_(select(DocChunk.id).where(DocChunk.doc_id == doc.id))
        )
    )
    session.execute(delete(DocChunk).where(DocChunk.doc_id == doc.id))
    session.commit()

    for idx, section in enumerate(sections):
        chunk = DocChunk(
            doc_id=doc.id,
            chunk_index=idx,
            symbol_name=section.title,
            chunk_type="section",
            content=section.content,
            content_hash=content_hash(section.content),
        )
        session.add(chunk)
        session.flush()  # need chunk.id for the citation_edge rows below

        claims_by_target: dict[str, list[str]] = {}
        for claim in section.claims:
            for target_id in claim.cited_chunk_ids:
                claims_by_target.setdefault(target_id, []).append(claim.text)

        for target_id_str, claim_texts in claims_by_target.items():
            try:
                target_uuid = UUID(target_id_str)
            except ValueError:
                continue  # model hallucinated a non-UUID id; deterministic check catches it
            if session.get(DocChunk, target_uuid) is None:
                continue  # cited a chunk id that doesn't exist; same as above
            session.add(
                CitationEdge(
                    source_chunk_id=chunk.id,
                    target_chunk_id=target_uuid,
                    edge_type="cites",
                    meta={"claims": claim_texts},
                )
            )

    session.commit()
    session.refresh(doc)
    return doc
