import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class WebhookEventStatus(str, enum.Enum):
    RECEIVED = "received"
    PROCESSED = "processed"
    FAILED = "failed"


class WebhookEvent(Base, UUIDPKMixin, TimestampMixin):
    """Idempotency + audit log for inbound webhooks. (source, delivery_key)
    is unique - a redelivered event is recognized and skipped rather than
    reprocessed. Signature verification happens before a row is ever
    written here; this table only ever holds requests that passed it."""

    __tablename__ = "webhook_event"
    __table_args__ = (
        UniqueConstraint("source", "delivery_key", name="uq_webhook_event_source_delivery_key"),
        Index("ix_webhook_event_source", "source"),
    )

    source: Mapped[str] = mapped_column(String(32), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    delivery_key: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[WebhookEventStatus] = mapped_column(
        Enum(
            WebhookEventStatus,
            name="webhook_event_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        default=WebhookEventStatus.RECEIVED,
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"WebhookEvent(id={self.id!r}, source={self.source!r}, event_type={self.event_type!r})"
