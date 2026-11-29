"""Schema audit fixes: status checks, user_roles timestamps, indexes that did nothing extra.

Revision ID: 0016
Revises: 0015

- order_status_events and shipment_events: CHECK constraints on the status columns, added NOT
  VALID and then validated, so writes are never blocked while old rows are checked.
- user_roles: created_at and updated_at. Existing rows get the time of this migration (their real
  grant time was never stored). A constant default: no table rewrite.
- 19 indexes whose columns are the start of another index are dropped CONCURRENTLY.
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

PARCEL = (
    "'pending', 'confirmed', 'packed', 'handed_to_courier', 'out_for_delivery', 'delivered', "
    "'cancelled', 'delivery_failed', 'returned_to_seller'"
)
COURIER = "'picked', 'in_transit', 'out_for_delivery', 'delivered', 'failed', 'returned', 'other'"
CHECKS = (
    ("order_status_events", "from_status", f"from_status IN ({PARCEL})"),
    ("order_status_events", "to_status", f"to_status IN ({PARCEL})"),
    ("shipment_events", "status", f"status IN ({COURIER})"),
)
# (table, column): index ix_<table>_<column> repeats the start of a wider index
REDUNDANT = (
    ("areas", "upazila_id"),
    ("cart_items", "cart_id"),
    ("districts", "division_id"),
    ("flash_sale_items", "flash_sale_id"),
    ("orders", "user_id"),
    ("payouts", "seller_id"),
    ("prescriptions", "user_id"),
    ("product_questions", "seller_id"),
    ("products", "status"),
    ("return_requests", "seller_id"),
    ("return_requests", "user_id"),
    ("review_votes", "review_id"),
    ("reviews", "seller_id"),
    ("seller_ledger_entries", "seller_id"),
    ("seller_orders", "seller_id"),
    ("support_tickets", "user_id"),
    ("upazilas", "district_id"),
    ("webhooks_inbox", "provider"),
    ("wishlist_items", "user_id"),
)


def upgrade() -> None:
    for column in ("created_at", "updated_at"):
        op.add_column(
            "user_roles",
            sa.Column(
                column, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
            ),
        )
    for table, column, condition in CHECKS:
        op.execute(
            f"ALTER TABLE {table} ADD CONSTRAINT ck_{table}_{column} CHECK ({condition}) NOT VALID"
        )
    # outside the migration's transaction: validating reads the table without blocking writes
    with op.get_context().autocommit_block():
        for table, column, _ in CHECKS:
            op.execute(f"ALTER TABLE {table} VALIDATE CONSTRAINT ck_{table}_{column}")
        for table, column in REDUNDANT:
            op.drop_index(
                f"ix_{table}_{column}",
                table_name=table,
                if_exists=True,
                postgresql_concurrently=True,
            )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        for table, column in REDUNDANT:
            op.create_index(
                f"ix_{table}_{column}",
                table,
                [column],
                if_not_exists=True,
                postgresql_concurrently=True,
            )
    for table, column, _ in CHECKS:
        op.drop_constraint(op.f(f"ck_{table}_{column}"), table, type_="check")
    for column in ("created_at", "updated_at"):
        op.drop_column("user_roles", column)
