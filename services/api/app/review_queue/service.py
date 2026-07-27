from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.citation_edge import CitationEdge
from app.models.doc import Doc
from app.models.doc_chunk import DocChunk
from app.models.review_task import ReviewDecision, ReviewTask
from app.models.source_artifact import SourceArtifact


@dataclass(frozen=True)
class CitationInfo:
    source_uri: str
    doc_path: str
    symbol_name: str | None
    locator: str


@dataclass(frozen=True)
class SectionInfo:
    title: str | None
    content: str
    citations: list[CitationInfo] = field(default_factory=list)


@dataclass(frozen=True)
class DocSnapshot:
    id: UUID
    path: str
    title: str | None
    sections: list[SectionInfo]


@dataclass(frozen=True)
class ReviewTaskSummary:
    id: UUID
    task_type: str
    status: str
    review_decision: str
    doc_id: UUID | None
    doc_path: str | None
    result: dict | None
    created_at: datetime
    completed_at: datetime | None


@dataclass(frozen=True)
class ReviewTaskDetail:
    id: UUID
    task_type: str
    status: str
    review_decision: str
    decided_at: datetime | None
    reviewer_note: str | None
    payload: dict
    result: dict | None
    doc: DocSnapshot | None
    original_doc: DocSnapshot | None
    created_at: datetime
    completed_at: datetime | None


def _locator(path: str, start_line: int | None, end_line: int | None) -> str:
    if start_line is None:
        return path
    if end_line is None or end_line == start_line:
        return f"{path}#L{start_line}"
    return f"{path}#L{start_line}-L{end_line}"


def _build_doc_snapshot(session: Session, doc_id: UUID | None) -> DocSnapshot | None:
    if doc_id is None:
        return None
    doc = session.get(Doc, doc_id)
    if doc is None:
        return None

    chunks = (
        session.execute(select(DocChunk).where(DocChunk.doc_id == doc.id).order_by(DocChunk.chunk_index))
        .scalars()
        .all()
    )

    sections = []
    for chunk in chunks:
        edges = (
            session.execute(select(CitationEdge).where(CitationEdge.source_chunk_id == chunk.id))
            .scalars()
            .all()
        )
        citations: list[CitationInfo] = []
        for edge in edges:
            target = session.get(DocChunk, edge.target_chunk_id)
            if target is None:
                continue
            target_doc = session.get(Doc, target.doc_id)
            if target_doc is None:
                continue
            source_artifact = session.get(SourceArtifact, target_doc.source_artifact_id)
            citations.append(
                CitationInfo(
                    source_uri=source_artifact.uri if source_artifact else "",
                    doc_path=target_doc.path,
                    symbol_name=target.symbol_name,
                    locator=_locator(target_doc.path, target.start_line, target.end_line),
                )
            )
        sections.append(SectionInfo(title=chunk.symbol_name, content=chunk.content, citations=citations))

    return DocSnapshot(id=doc.id, path=doc.path, title=doc.title, sections=sections)


def list_review_tasks(
    session: Session,
    *,
    decision: ReviewDecision | None = None,
    task_type: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ReviewTaskSummary], int]:
    stmt = select(ReviewTask, Doc.path).outerjoin(Doc, ReviewTask.doc_id == Doc.id)
    if decision is not None:
        stmt = stmt.where(ReviewTask.review_decision == decision)
    if task_type is not None:
        stmt = stmt.where(ReviewTask.task_type == task_type)

    total = session.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    stmt = stmt.order_by(ReviewTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    rows = session.execute(stmt).all()

    items = [
        ReviewTaskSummary(
            id=task.id,
            task_type=task.task_type,
            status=task.status.value,
            review_decision=task.review_decision.value,
            doc_id=task.doc_id,
            doc_path=doc_path,
            result=task.result,
            created_at=task.created_at,
            completed_at=task.completed_at,
        )
        for task, doc_path in rows
    ]
    return items, total


def get_review_task_detail(session: Session, task_id: UUID) -> ReviewTaskDetail | None:
    task = session.get(ReviewTask, task_id)
    if task is None:
        return None

    original_doc_id = None
    if task.task_type == "update_doc":
        raw = (task.payload or {}).get("original_doc_id")
        if raw:
            original_doc_id = UUID(raw)

    return ReviewTaskDetail(
        id=task.id,
        task_type=task.task_type,
        status=task.status.value,
        review_decision=task.review_decision.value,
        decided_at=task.decided_at,
        reviewer_note=task.reviewer_note,
        payload=task.payload,
        result=task.result,
        doc=_build_doc_snapshot(session, task.doc_id),
        original_doc=_build_doc_snapshot(session, original_doc_id),
        created_at=task.created_at,
        completed_at=task.completed_at,
    )


def set_review_decision(
    session: Session, task_id: UUID, decision: ReviewDecision, note: str | None
) -> ReviewTask | None:
    task = session.get(ReviewTask, task_id)
    if task is None:
        return None

    task.review_decision = decision
    task.decided_at = datetime.now(UTC)
    if note is not None:
        task.reviewer_note = note

    session.commit()
    session.refresh(task)
    return task
