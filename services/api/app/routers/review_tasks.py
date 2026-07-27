from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.models.review_task import ReviewDecision
from app.review_queue.service import get_review_task_detail, list_review_tasks, set_review_decision

router = APIRouter()


class ReviewTaskSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_type: str
    status: str
    review_decision: str
    doc_id: UUID | None
    doc_path: str | None
    result: dict | None
    created_at: datetime
    completed_at: datetime | None


class ReviewTaskListResponse(BaseModel):
    items: list[ReviewTaskSummaryResponse]
    total: int
    page: int
    page_size: int


class CitationInfoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_uri: str
    doc_path: str
    symbol_name: str | None
    locator: str


class SectionInfoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    title: str | None
    content: str
    citations: list[CitationInfoResponse]


class DocSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    path: str
    title: str | None
    sections: list[SectionInfoResponse]


class ReviewTaskDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_type: str
    status: str
    review_decision: str
    decided_at: datetime | None
    reviewer_note: str | None
    payload: dict
    result: dict | None
    doc: DocSnapshotResponse | None
    original_doc: DocSnapshotResponse | None
    created_at: datetime
    completed_at: datetime | None


class ReviewDecisionRequest(BaseModel):
    decision: Literal["approved", "changes_requested", "rejected"]
    note: str | None = None


@router.get("/review-tasks")
def list_review_tasks_endpoint(
    decision: Literal["pending", "approved", "changes_requested", "rejected"] | None = Query(None),
    task_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> ReviewTaskListResponse:
    items, total = list_review_tasks(
        session,
        decision=ReviewDecision(decision) if decision else None,
        task_type=task_type,
        page=page,
        page_size=page_size,
    )
    return ReviewTaskListResponse(
        items=[ReviewTaskSummaryResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/review-tasks/{task_id}")
def get_review_task_endpoint(
    task_id: UUID, session: Session = Depends(get_session)
) -> ReviewTaskDetailResponse:
    detail = get_review_task_detail(session, task_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="review task not found")
    return ReviewTaskDetailResponse.model_validate(detail)


@router.post("/review-tasks/{task_id}/decision")
def decide_review_task_endpoint(
    task_id: UUID, request: ReviewDecisionRequest, session: Session = Depends(get_session)
) -> ReviewTaskSummaryResponse:
    task = set_review_decision(session, task_id, ReviewDecision(request.decision), request.note)
    if task is None:
        raise HTTPException(status_code=404, detail="review task not found")
    return ReviewTaskSummaryResponse(
        id=task.id,
        task_type=task.task_type,
        status=task.status.value,
        review_decision=task.review_decision.value,
        doc_id=task.doc_id,
        doc_path=None,
        result=task.result,
        created_at=task.created_at,
        completed_at=task.completed_at,
    )
