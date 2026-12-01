"""order_status_events by month.

Revision ID: 0023
Revises: 0022
"""

from migrations.partitioning import partition, unpartition

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    partition("order_status_events")


def downgrade() -> None:
    unpartition("order_status_events")
