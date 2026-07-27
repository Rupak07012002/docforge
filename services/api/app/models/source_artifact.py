from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

if TYPE_CHECKING:
    from app.models.doc import Doc


class SourceArtifact(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "source_artifact"
    __table_args__ = (
        UniqueConstraint("source_type", "external_id", name="uq_source_artifact_type_external_id"),
    )

    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id: Mapped[str] = mapped_column(String(512), nullable=False)
    uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    ref: Mapped[str] = mapped_column(String(255), nullable=False, default="HEAD")
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    last_ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    docs: Mapped[list["Doc"]] = relationship(
        back_populates="source_artifact", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"SourceArtifact(id={self.id!r}, source_type={self.source_type!r}, external_id={self.external_id!r})"
