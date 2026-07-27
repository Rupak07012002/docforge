from typing import TYPE_CHECKING
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import Computed, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

if TYPE_CHECKING:
    from app.models.doc import Doc

# Must match the dimension baked into the HNSW index in
# migrations/versions/0002_ingestion_tables.py and settings.embedding_dim.
EMBEDDING_DIM = 1536


class DocChunk(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "doc_chunk"
    __table_args__ = (
        UniqueConstraint("doc_id", "chunk_index", name="uq_doc_chunk_doc_index"),
        Index("ix_doc_chunk_doc_id", "doc_id"),
    )

    doc_id: Mapped[UUID] = mapped_column(ForeignKey("doc.id", ondelete="CASCADE"), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    symbol_name: Mapped[str | None] = mapped_column(String(512), nullable=True)
    chunk_type: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # Postgres-maintained, used for full-text search (see migration 0003 for
    # the matching GIN index). Never written from Python.
    content_tsv: Mapped[str | None] = mapped_column(
        TSVECTOR, Computed("to_tsvector('english', content)", persisted=True), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    start_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    token_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)

    doc: Mapped["Doc"] = relationship(back_populates="chunks")

    def __repr__(self) -> str:
        return f"DocChunk(id={self.id!r}, doc_id={self.doc_id!r}, chunk_index={self.chunk_index!r})"
