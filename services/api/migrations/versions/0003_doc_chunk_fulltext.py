"""doc_chunk full-text search: generated tsvector column + GIN index

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-27

"""
from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE doc_chunk ADD COLUMN content_tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('english', content)) STORED"
    )
    op.execute("CREATE INDEX ix_doc_chunk_content_tsv ON doc_chunk USING gin (content_tsv)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_doc_chunk_content_tsv")
    op.execute("ALTER TABLE doc_chunk DROP COLUMN IF EXISTS content_tsv")
