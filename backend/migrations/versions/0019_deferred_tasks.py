"""Tasks that could not be queued, kept until the queue is back.

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    stamp = sa.DateTime(timezone=True)
    op.create_table(
        "deferred_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("args", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", stamp, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", stamp, nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deferred_tasks")),
    )
    op.create_index("ix_deferred_tasks_created", "deferred_tasks", ["created_at", "id"])


def downgrade() -> None:
    op.drop_table("deferred_tasks")
