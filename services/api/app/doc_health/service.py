from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.doc import Doc
from app.models.review_task import ReviewDecision, ReviewTask
from app.models.source_artifact import SourceArtifact

SORTABLE_FIELDS = {"path", "health_score", "status", "last_verified_at", "updated_at"}
STATUSES = {"unreviewed", "needs_review", "drifted", "healthy"}


@dataclass(frozen=True)
class DocHealth:
    id: UUID
    path: str
    title: str | None
    doc_type: str
    source_artifact_id: UUID
    source_uri: str
    health_score: float | None
    status: str
    last_verified_at: datetime | None
    updated_at: datetime


def _latest_review_task_by_doc(session: Session) -> dict[UUID, ReviewTask]:
    """One row per doc_id: whichever review_task was created most recently.
    Small-corpus scaffold; for large doc counts this (and list_doc_health's
    in-Python sort/filter/paginate below) should move into SQL."""
    stmt = (
        select(ReviewTask)
        .distinct(ReviewTask.doc_id)
        .where(ReviewTask.doc_id.is_not(None))
        .order_by(ReviewTask.doc_id, ReviewTask.created_at.desc())
    )
    return {task.doc_id: task for task in session.execute(stmt).scalars()}


def _derive_health(task: ReviewTask | None) -> tuple[float | None, str, datetime | None]:
    if task is None:
        return None, "unreviewed", None

    health_score = None
    if task.result:
        scores = [task.result.get(k) for k in ("faithfulness", "coverage", "clarity")]
        scores = [s for s in scores if isinstance(s, int | float)]
        if scores:
            health_score = sum(scores) / len(scores)

    last_verified_at = task.decided_at if task.review_decision == ReviewDecision.APPROVED else None

    if task.task_type == "drift_flag" and task.review_decision == ReviewDecision.PENDING:
        status = "drifted"
    elif task.review_decision == ReviewDecision.APPROVED:
        status = "healthy"
    else:  # pending, changes_requested, rejected
        status = "needs_review"

    return health_score, status, last_verified_at


def _sorted(items: list[DocHealth], sort: str, reverse: bool) -> list[DocHealth]:
    with_value = [i for i in items if getattr(i, sort) is not None]
    without_value = [i for i in items if getattr(i, sort) is None]
    with_value.sort(key=lambda i: getattr(i, sort), reverse=reverse)
    return with_value + without_value  # missing values always sort last


def list_doc_health(
    session: Session,
    *,
    sort: str = "updated_at",
    order: str = "desc",
    status: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[DocHealth], int]:
    sort_field = sort if sort in SORTABLE_FIELDS else "updated_at"
    latest_tasks = _latest_review_task_by_doc(session)

    stmt = select(Doc, SourceArtifact.uri).join(SourceArtifact, Doc.source_artifact_id == SourceArtifact.id)
    if search:
        stmt = stmt.where(Doc.path.ilike(f"%{search}%"))

    items = []
    for doc, source_uri in session.execute(stmt).all():
        health_score, doc_status, last_verified_at = _derive_health(latest_tasks.get(doc.id))
        items.append(
            DocHealth(
                id=doc.id,
                path=doc.path,
                title=doc.title,
                doc_type=doc.doc_type,
                source_artifact_id=doc.source_artifact_id,
                source_uri=source_uri,
                health_score=health_score,
                status=doc_status,
                last_verified_at=last_verified_at,
                updated_at=doc.updated_at,
            )
        )

    if status and status in STATUSES:
        items = [i for i in items if i.status == status]

    items = _sorted(items, sort_field, reverse=(order == "desc"))

    total = len(items)
    start = (page - 1) * page_size
    return items[start : start + page_size], total
