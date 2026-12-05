"""Cash on delivery is collected per parcel.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("seller_orders", sa.Column("cash_collected_poisha", sa.BigInteger()))
    op.add_column("seller_orders", sa.Column("cash_collected_at", sa.DateTime(timezone=True)))
    # parcels delivered before this change: the rider collected their goods and delivery share
    op.execute(
        """
        UPDATE seller_orders AS o
        SET cash_collected_poisha = o.subtotal_poisha - o.discount_poisha + o.delivery_fee_poisha,
            cash_collected_at = coalesce(
                (SELECT max(e.created_at) FROM order_status_events e
                 WHERE e.seller_order_id = o.id AND e.to_status = 'delivered'),
                o.updated_at)
        WHERE o.status = 'delivered'
        """
    )


def downgrade() -> None:
    op.drop_column("seller_orders", "cash_collected_at")
    op.drop_column("seller_orders", "cash_collected_poisha")
