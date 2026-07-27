"""ingestion tables: source_artifact, doc, doc_chunk, citation_edge, review_task

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-20

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

# Must match app.models.doc_chunk.EMBEDDING_DIM.
EMBEDDING_DIM = 1536


def upgrade() -> None:
    op.create_table(
        "source_artifact",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("external_id", sa.String(length=512), nullable=False),
        sa.Column("uri", sa.String(length=1024), nullable=False),
        sa.Column("ref", sa.String(length=255), nullable=False, server_default="HEAD"),
        sa.Column(
            "meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"
        ),
        sa.Column("last_ingested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("source_type", "external_id", name="uq_source_artifact_type_external_id"),
    )

    op.create_table(
        "doc",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source_artifact_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("source_artifact.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("path", sa.String(length=1024), nullable=False),
        sa.Column("doc_type", sa.String(length=16), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=512), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("source_artifact_id", "path", name="uq_doc_source_path"),
    )
    op.create_index("ix_doc_source_artifact_id", "doc", ["source_artifact_id"])

    op.create_table(
        "doc_chunk",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "doc_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doc.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("symbol_name", sa.String(length=512), nullable=True),
        sa.Column("chunk_type", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=True),
        sa.Column("end_line", sa.Integer(), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("embedding", Vector(EMBEDDING_DIM), nullable=True),
        sa.Column("embedding_model", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("doc_id", "chunk_index", name="uq_doc_chunk_doc_index"),
    )
    op.create_index("ix_doc_chunk_doc_id", "doc_chunk", ["doc_id"])
    op.execute(
        "CREATE INDEX ix_doc_chunk_embedding_hnsw ON doc_chunk "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    op.create_table(
        "citation_edge",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source_chunk_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("doc_chunk.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column(
            "target_chunk_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("doc_chunk.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("edge_type", sa.String(length=32), nullable=False),
        sa.Column(
            "meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "source_chunk_id", "target_chunk_id", "edge_type", name="uq_citation_edge"
        ),
        sa.CheckConstraint(
            "source_chunk_id != target_chunk_id", name="ck_citation_edge_no_self_loop"
        ),
    )
    op.create_index("ix_citation_edge_source_chunk_id", "citation_edge", ["source_chunk_id"])
    op.create_index("ix_citation_edge_target_chunk_id", "citation_edge", ["target_chunk_id"])

    review_task_status = postgresql.ENUM(
        "pending", "running", "succeeded", "failed", name="review_task_status", create_type=False
    )
    review_task_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "review_task",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("task_type", sa.String(length=64), nullable=False),
        sa.Column("status", review_task_status, nullable=False, server_default="pending"),
        sa.Column("celery_task_id", sa.String(length=255), nullable=True),
        sa.Column(
            "source_artifact_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("source_artifact.id", ondelete="CASCADE"), nullable=True,
        ),
        sa.Column(
            "doc_id", postgresql.UUID(as_uuid=True),
            sa.ForeignKey("doc.id", ondelete="SET NULL"), nullable=True,
        ),
        sa.Column(
            "payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"
        ),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_review_task_celery_task_id", "review_task", ["celery_task_id"])


def downgrade() -> None:
    op.drop_index("ix_review_task_celery_task_id", table_name="review_task")
    op.drop_table("review_task")
    op.execute("DROP TYPE IF EXISTS review_task_status")

    op.drop_index("ix_citation_edge_target_chunk_id", table_name="citation_edge")
    op.drop_index("ix_citation_edge_source_chunk_id", table_name="citation_edge")
    op.drop_table("citation_edge")

    op.execute("DROP INDEX IF EXISTS ix_doc_chunk_embedding_hnsw")
    op.drop_index("ix_doc_chunk_doc_id", table_name="doc_chunk")
    op.drop_table("doc_chunk")

    op.drop_index("ix_doc_source_artifact_id", table_name="doc")
    op.drop_table("doc")

    op.drop_table("source_artifact")
