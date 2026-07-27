from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class CitationEdge(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "citation_edge"
    __table_args__ = (
        UniqueConstraint(
            "source_chunk_id", "target_chunk_id", "edge_type", name="uq_citation_edge"
        ),
        CheckConstraint("source_chunk_id != target_chunk_id", name="ck_citation_edge_no_self_loop"),
        Index("ix_citation_edge_source_chunk_id", "source_chunk_id"),
        Index("ix_citation_edge_target_chunk_id", "target_chunk_id"),
    )

    source_chunk_id: Mapped[UUID] = mapped_column(
        ForeignKey("doc_chunk.id", ondelete="CASCADE"), nullable=False
    )
    target_chunk_id: Mapped[UUID] = mapped_column(
        ForeignKey("doc_chunk.id", ondelete="CASCADE"), nullable=False
    )
    edge_type: Mapped[str] = mapped_column(String(32), nullable=False)
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    def __repr__(self) -> str:
        return (
            f"CitationEdge(source_chunk_id={self.source_chunk_id!r}, "
            f"target_chunk_id={self.target_chunk_id!r}, edge_type={self.edge_type!r})"
        )
