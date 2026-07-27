"""webhook_event table for idempotent webhook ingestion

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-16

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    webhook_event_status = postgresql.ENUM(
        "received", "processed", "failed", name="webhook_event_status", create_type=False
    )
    webhook_event_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "webhook_event",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("delivery_key", sa.String(length=255), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", webhook_event_status, nullable=False, server_default="received"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("source", "delivery_key", name="uq_webhook_event_source_delivery_key"),
    )
    op.create_index("ix_webhook_event_source", "webhook_event", ["source"])


def downgrade() -> None:
    op.drop_index("ix_webhook_event_source", table_name="webhook_event")
    op.drop_table("webhook_event")
    op.execute("DROP TYPE IF EXISTS webhook_event_status")
