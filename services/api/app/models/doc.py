from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

if TYPE_CHECKING:
    from app.models.doc_chunk import DocChunk
    from app.models.source_artifact import SourceArtifact


class Doc(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "doc"
    __table_args__ = (
        UniqueConstraint("source_artifact_id", "path", name="uq_doc_source_path"),
        Index("ix_doc_source_artifact_id", "source_artifact_id"),
    )

    source_artifact_id: Mapped[UUID] = mapped_column(
        ForeignKey("source_artifact.id", ondelete="CASCADE"), nullable=False
    )
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(16), nullable=False)
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    source_artifact: Mapped["SourceArtifact"] = relationship(back_populates="docs")
    chunks: Mapped[list["DocChunk"]] = relationship(
        back_populates="doc", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"Doc(id={self.id!r}, path={self.path!r}, doc_type={self.doc_type!r})"
