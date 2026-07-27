"""review_task: add review_decision, decided_at, reviewer_note

Revision ID: 0004
Revises: 0003
Create Date: 2026-08-03

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    review_decision = postgresql.ENUM(
        "pending", "approved", "changes_requested", "rejected", name="review_decision", create_type=False
    )
    review_decision.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "review_task",
        sa.Column("review_decision", review_decision, nullable=False, server_default="pending"),
    )
    op.add_column("review_task", sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("review_task", sa.Column("reviewer_note", sa.Text(), nullable=True))
    op.create_index("ix_review_task_review_decision", "review_task", ["review_decision"])


def downgrade() -> None:
    op.drop_index("ix_review_task_review_decision", table_name="review_task")
    op.drop_column("review_task", "reviewer_note")
    op.drop_column("review_task", "decided_at")
    op.drop_column("review_task", "review_decision")
    op.execute("DROP TYPE IF EXISTS review_decision")
