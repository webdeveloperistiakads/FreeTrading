"""shipment_events by month.

Revision ID: 0024
Revises: 0023
"""

from migrations.partitioning import partition, unpartition

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    partition("shipment_events")


def downgrade() -> None:
    unpartition("shipment_events")
