from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.doc_health.service import list_doc_health

router = APIRouter()


class DocHealthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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


class DocHealthListResponse(BaseModel):
    items: list[DocHealthResponse]
    total: int
    page: int
    page_size: int


@router.get("/docs")
def list_docs(
    sort: str = Query("updated_at"),
    order: Literal["asc", "desc"] = Query("desc"),
    status: str | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> DocHealthListResponse:
    items, total = list_doc_health(
        session, sort=sort, order=order, status=status, search=search, page=page, page_size=page_size
    )
    return DocHealthListResponse(
        items=[DocHealthResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )
