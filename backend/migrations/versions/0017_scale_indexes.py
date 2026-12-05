"""Indexes for the queries that were slow on a large database (docs/db-performance.md).

Revision ID: 0017
Revises: 0016

All built CONCURRENTLY, outside a transaction: writes go on while they are made.
ix_payments_status is replaced by (status, created_at, id), which starts with the same column.
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

# name -> (table, what is indexed)
TRIGRAM = {
    "ix_orders_number_trgm": ("orders", "number"),
    "ix_orders_ship_phone_trgm": ("orders", "ship_phone"),
    "ix_seller_orders_number_trgm": ("seller_orders", "number"),
    "ix_users_name_trgm": ("users", "name"),
    "ix_users_phone_trgm": ("users", "phone"),
    "ix_users_email_trgm": ("users", "(CAST(email AS TEXT))"),
}
SORTED = {
    "ix_products_status_created": ("products", "status, created_at, id"),
    "ix_payments_status_created": ("payments", "status, created_at, id"),
}


def _create(name: str, definition: str) -> None:
    # an interrupted CONCURRENTLY build leaves an unusable index behind: remove it first
    op.execute(
        # the names come from the two tables above, never from input
        f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_index WHERE indexrelid = to_regclass('{name}') "  # noqa: S608  # nosec B608
        f"AND NOT indisvalid) THEN EXECUTE 'DROP INDEX {name}'; END IF; END $$"
    )
    op.execute(f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {name} ON {definition}")


def upgrade() -> None:
    with op.get_context().autocommit_block():
        for name, (table, column) in TRIGRAM.items():
            _create(name, f"{table} USING gin ({column} gin_trgm_ops)")
        for name, (table, columns) in SORTED.items():
            _create(name, f"{table} ({columns})")
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_payments_status")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        _create("ix_payments_status", "payments (status)")
        for name in (*TRIGRAM, *SORTED):
            op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {name}")
