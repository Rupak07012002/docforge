from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.review_task import ReviewTask, ReviewTaskStatus


def enqueue_review(
    session: Session,
    *,
    task_type: str,
    doc_id: UUID | None = None,
    source_artifact_id: UUID | None = None,
    payload: dict,
    result: dict,
) -> ReviewTask:
    """Always creates a review_task, regardless of whether the eval gate
    passed. A human makes the publish call either way; `result` carries the
    eval outcome and failing reasons (if any) to guide that review. status
    reflects the graph's own execution outcome (it ran to completion), not
    whether the content passed the eval gate — that's `result['passed']`.
    """
    task = ReviewTask(
        task_type=task_type,
        status=ReviewTaskStatus.SUCCEEDED,
        doc_id=doc_id,
        source_artifact_id=source_artifact_id,
        payload=payload,
        result=result,
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    return task
