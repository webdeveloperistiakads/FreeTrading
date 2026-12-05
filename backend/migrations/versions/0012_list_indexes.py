"""Indexes for the newest-first lists and shop filters that had none.

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

INDEXES = (
    ("ix_audit_logs_created", "audit_logs", ["created_at", "id"]),
    ("ix_support_tickets_created", "support_tickets", ["created_at", "id"]),
    ("ix_support_tickets_user_created", "support_tickets", ["user_id", "created_at", "id"]),
    ("ix_payouts_seller_created", "payouts", ["seller_id", "created_at", "id"]),
    ("ix_refunds_created", "refunds", ["created_at", "id"]),
    ("ix_return_requests_user_created", "return_requests", ["user_id", "created_at", "id"]),
    ("ix_reviews_created", "reviews", ["created_at", "id"]),
    ("ix_reviews_seller_created", "reviews", ["seller_id", "created_at", "id"]),
    ("ix_product_questions_seller_created", "product_questions", ["seller_id", "created_at", "id"]),
    ("ix_prescriptions_user_created", "prescriptions", ["user_id", "created_at", "id"]),
    ("ix_seller_orders_seller_status", "seller_orders", ["seller_id", "status"]),
    ("ix_seller_orders_cash_collected_at", "seller_orders", ["cash_collected_at"]),
)


def upgrade() -> None:
    # The tables are small today. Once they are big, build new indexes with CONCURRENTLY.
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
