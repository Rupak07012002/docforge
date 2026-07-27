import enum
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class ReviewTaskStatus(str, enum.Enum):
    """The task's own execution outcome (did the ingestion/agent run
    complete), independent of whether a human has reviewed its content."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class ReviewDecision(str, enum.Enum):
    """A human reviewer's decision on this task's content (a drafted doc,
    a proposed reconciliation, or a drift flag). Separate from
    ReviewTaskStatus: a task can be status=succeeded and still be
    decision=pending, waiting on a person."""

    PENDING = "pending"
    APPROVED = "approved"
    CHANGES_REQUESTED = "changes_requested"
    REJECTED = "rejected"


class ReviewTask(Base, UUIDPKMixin, TimestampMixin):
    """Tracks a unit of async work: an ingestion run, or a flagged doc/chunk
    awaiting human review (e.g. after the code it cites changed)."""

    __tablename__ = "review_task"
    __table_args__ = (
        Index("ix_review_task_celery_task_id", "celery_task_id"),
        Index("ix_review_task_review_decision", "review_decision"),
    )

    task_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[ReviewTaskStatus] = mapped_column(
        Enum(ReviewTaskStatus, name="review_task_status", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=ReviewTaskStatus.PENDING,
    )
    review_decision: Mapped[ReviewDecision] = mapped_column(
        Enum(ReviewDecision, name="review_decision", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
        default=ReviewDecision.PENDING,
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewer_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_artifact_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="CASCADE"), nullable=True
    )
    doc_id: Mapped[UUID | None] = mapped_column(ForeignKey("doc.id", ondelete="SET NULL"), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"ReviewTask(id={self.id!r}, task_type={self.task_type!r}, status={self.status!r})"
