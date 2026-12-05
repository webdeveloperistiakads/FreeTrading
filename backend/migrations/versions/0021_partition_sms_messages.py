"""sms_messages by month.

Revision ID: 0021
Revises: 0020

A trigger keeps one row for one id (the task's id), which the new primary key no longer does.
"""

from alembic import op

from migrations.partitioning import partition, unpartition

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    partition("sms_messages")


def downgrade() -> None:
    unpartition("sms_messages")
    op.execute("DROP FUNCTION IF EXISTS freya_sms_id_once()")
