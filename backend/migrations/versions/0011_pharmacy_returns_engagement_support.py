"""Phase 7: prescriptions, return requests, wishlist, reviews, questions and support tickets.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE return_number_seq START 1")
    op.execute("CREATE SEQUENCE ticket_number_seq START 1001")
    # Stars now come only from real reviews, and there are none yet: drop the demo numbers.
    op.execute("UPDATE products SET rating_avg = 0, rating_count = 0")
    op.execute("UPDATE sellers SET rating_avg = 0, positive_pct = 0")
    op.create_table(
        "prescriptions",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("file_key", sa.String(length=255), nullable=False),
        sa.Column(
            "extra_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("file_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=10), server_default="pending", nullable=False),
        sa.Column("patient_name", sa.String(length=120), nullable=False),
        sa.Column("notes", sa.String(length=500), server_default="", nullable=False),
        sa.Column("doctor_name", sa.String(length=120), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("allowed_product_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("reviewed_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.String(length=300), nullable=True),
        sa.Column("files_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status <> 'approved' OR expires_on IS NOT NULL",
            name=op.f("ck_prescriptions_approved_has_expiry"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired')",
            name=op.f("ck_prescriptions_status"),
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["users.id"], name=op.f("fk_prescriptions_reviewed_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_prescriptions_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescriptions")),
    )
    op.create_index(
        op.f("ix_prescriptions_expires_on"), "prescriptions", ["expires_on"], unique=False
    )
    op.create_index(
        "ix_prescriptions_queue", "prescriptions", ["status", "created_at"], unique=False
    )
    op.create_index(
        op.f("ix_prescriptions_reviewed_at"), "prescriptions", ["reviewed_at"], unique=False
    )
    op.create_index(
        op.f("ix_prescriptions_reviewed_by"), "prescriptions", ["reviewed_by"], unique=False
    )
    op.create_index(op.f("ix_prescriptions_user_id"), "prescriptions", ["user_id"], unique=False)
    op.create_table(
        "support_tickets",
        sa.Column("number", sa.String(length=20), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("topic", sa.String(length=60), nullable=False),
        sa.Column("order_number", sa.String(length=28), nullable=True),
        sa.Column("message", sa.String(length=3000), nullable=False),
        sa.Column("reply_by", sa.String(length=5), server_default="sms", nullable=False),
        sa.Column("status", sa.String(length=18), server_default="open", nullable=False),
        sa.Column("assigned_to", sa.UUID(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reply_by IN ('call', 'sms', 'email')", name=op.f("ck_support_tickets_reply_by")
        ),
        sa.CheckConstraint(
            "status IN ('open', 'waiting_customer', 'resolved', 'closed')",
            name=op.f("ck_support_tickets_status"),
        ),
        sa.ForeignKeyConstraint(
            ["assigned_to"], ["users.id"], name=op.f("fk_support_tickets_assigned_to_users")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_support_tickets_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_support_tickets")),
        sa.UniqueConstraint("number", name=op.f("uq_support_tickets_number")),
    )
    op.create_index(
        op.f("ix_support_tickets_assigned_to"), "support_tickets", ["assigned_to"], unique=False
    )
    op.create_index(
        "ix_support_tickets_status", "support_tickets", ["status", "updated_at", "id"], unique=False
    )
    op.create_index(
        op.f("ix_support_tickets_user_id"), "support_tickets", ["user_id"], unique=False
    )
    op.create_table(
        "prescription_reviews",
        sa.Column("prescription_id", sa.UUID(), nullable=False),
        sa.Column("decision", sa.String(length=10), nullable=False),
        sa.Column("reviewer_id", sa.UUID(), nullable=True),
        sa.Column("reason", sa.String(length=300), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "decision IN ('approved', 'rejected', 'expired')",
            name=op.f("ck_prescription_reviews_decision"),
        ),
        sa.ForeignKeyConstraint(
            ["prescription_id"],
            ["prescriptions.id"],
            name=op.f("fk_prescription_reviews_prescription_id_prescriptions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"], ["users.id"], name=op.f("fk_prescription_reviews_reviewer_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_prescription_reviews")),
    )
    op.create_index(
        op.f("ix_prescription_reviews_prescription_id"),
        "prescription_reviews",
        ["prescription_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_prescription_reviews_reviewer_id"),
        "prescription_reviews",
        ["reviewer_id"],
        unique=False,
    )
    op.create_table(
        "ticket_messages",
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("author_type", sa.String(length=8), nullable=False),
        sa.Column("author_id", sa.UUID(), nullable=True),
        sa.Column("body", sa.String(length=3000), nullable=False),
        sa.Column(
            "attachment_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "author_type IN ('customer', 'staff')", name=op.f("ck_ticket_messages_author_type")
        ),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name=op.f("fk_ticket_messages_author_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"],
            ["support_tickets.id"],
            name=op.f("fk_ticket_messages_ticket_id_support_tickets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ticket_messages")),
    )
    op.create_index(
        op.f("ix_ticket_messages_author_id"), "ticket_messages", ["author_id"], unique=False
    )
    op.create_index(
        op.f("ix_ticket_messages_ticket_id"), "ticket_messages", ["ticket_id"], unique=False
    )
    op.create_table(
        "product_questions",
        sa.Column("product_id", sa.UUID(), nullable=False),
        sa.Column("seller_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("body", sa.String(length=500), nullable=False),
        sa.Column("answer", sa.String(length=1000), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_product_questions_product_id_products")
        ),
        sa.ForeignKeyConstraint(
            ["seller_id"], ["sellers.id"], name=op.f("fk_product_questions_seller_id_sellers")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_product_questions_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_questions")),
    )
    op.create_index(
        "ix_product_questions_product",
        "product_questions",
        ["product_id", "created_at", "id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_product_questions_seller_id"), "product_questions", ["seller_id"], unique=False
    )
    op.create_index(
        op.f("ix_product_questions_user_id"), "product_questions", ["user_id"], unique=False
    )
    op.create_table(
        "wishlist_items",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("product_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_wishlist_items_product_id_products")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_wishlist_items_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_wishlist_items")),
        sa.UniqueConstraint("user_id", "product_id", name=op.f("uq_wishlist_items_user_id")),
    )
    op.create_index(
        op.f("ix_wishlist_items_product_id"), "wishlist_items", ["product_id"], unique=False
    )
    op.create_index(op.f("ix_wishlist_items_user_id"), "wishlist_items", ["user_id"], unique=False)
    op.create_table(
        "return_requests",
        sa.Column("number", sa.String(length=20), nullable=False),
        sa.Column("order_id", sa.UUID(), nullable=False),
        sa.Column("seller_order_id", sa.UUID(), nullable=False),
        sa.Column("seller_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="requested", nullable=False),
        sa.Column("reason", sa.String(length=20), nullable=False),
        sa.Column("description", sa.String(length=1000), server_default="", nullable=False),
        sa.Column(
            "photo_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("resolution", sa.String(length=12), nullable=False),
        sa.Column("refund_method", sa.String(length=8), nullable=False),
        sa.Column("decided_by", sa.UUID(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decision_reason", sa.String(length=300), nullable=True),
        sa.Column("pickup_courier", sa.String(length=10), nullable=True),
        sa.Column("pickup_tracking_code", sa.String(length=80), nullable=True),
        sa.Column("pickup_error", sa.String(length=300), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "reason IN ('damaged', 'wrong_item', 'not_as_described', 'size_issue', 'changed_mind')",
            name=op.f("ck_return_requests_reason"),
        ),
        sa.CheckConstraint(
            "refund_method IN ('cash', 'bkash', 'nagad', 'bank')",
            name=op.f("ck_return_requests_refund_method"),
        ),
        sa.CheckConstraint(
            "resolution IN ('refund', 'replacement')", name=op.f("ck_return_requests_resolution")
        ),
        sa.CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'pickup_booked', 'received', 'refunded', 'closed')",
            name=op.f("ck_return_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"], ["users.id"], name=op.f("fk_return_requests_decided_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name=op.f("fk_return_requests_order_id_orders")
        ),
        sa.ForeignKeyConstraint(
            ["seller_id"], ["sellers.id"], name=op.f("fk_return_requests_seller_id_sellers")
        ),
        sa.ForeignKeyConstraint(
            ["seller_order_id"],
            ["seller_orders.id"],
            name=op.f("fk_return_requests_seller_order_id_seller_orders"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_return_requests_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_requests")),
        sa.UniqueConstraint("number", name=op.f("uq_return_requests_number")),
    )
    op.create_index(
        op.f("ix_return_requests_created_at"), "return_requests", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_return_requests_decided_by"), "return_requests", ["decided_by"], unique=False
    )
    op.create_index(
        op.f("ix_return_requests_order_id"), "return_requests", ["order_id"], unique=False
    )
    op.create_index(
        op.f("ix_return_requests_seller_id"), "return_requests", ["seller_id"], unique=False
    )
    op.create_index(
        op.f("ix_return_requests_seller_order_id"),
        "return_requests",
        ["seller_order_id"],
        unique=False,
    )
    op.create_index(
        "ix_return_requests_seller_status",
        "return_requests",
        ["seller_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(op.f("ix_return_requests_status"), "return_requests", ["status"], unique=False)
    op.create_index(
        op.f("ix_return_requests_user_id"), "return_requests", ["user_id"], unique=False
    )
    op.create_table(
        "return_items",
        sa.Column("return_request_id", sa.UUID(), nullable=False),
        sa.Column("order_item_id", sa.UUID(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("qty > 0", name=op.f("ck_return_items_qty_positive")),
        sa.ForeignKeyConstraint(
            ["order_item_id"],
            ["order_items.id"],
            name=op.f("fk_return_items_order_item_id_order_items"),
        ),
        sa.ForeignKeyConstraint(
            ["return_request_id"],
            ["return_requests.id"],
            name=op.f("fk_return_items_return_request_id_return_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_return_items")),
    )
    op.create_index(
        op.f("ix_return_items_order_item_id"), "return_items", ["order_item_id"], unique=False
    )
    op.create_index(
        op.f("ix_return_items_return_request_id"),
        "return_items",
        ["return_request_id"],
        unique=False,
    )
    op.create_table(
        "reviews",
        sa.Column("product_id", sa.UUID(), nullable=False),
        sa.Column("seller_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("order_item_id", sa.UUID(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=120), server_default="", nullable=False),
        sa.Column("body", sa.String(length=2000), server_default="", nullable=False),
        sa.Column(
            "photo_keys",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("verified_buyer", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("helpful_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("seller_reply", sa.String(length=1000), nullable=True),
        sa.Column("seller_replied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hidden_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hidden_by", sa.UUID(), nullable=True),
        sa.Column("hidden_reason", sa.String(length=300), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("clock_timestamp()"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name=op.f("ck_reviews_rating")),
        sa.ForeignKeyConstraint(
            ["hidden_by"], ["users.id"], name=op.f("fk_reviews_hidden_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"], ["order_items.id"], name=op.f("fk_reviews_order_item_id_order_items")
        ),
        sa.ForeignKeyConstraint(
            ["product_id"], ["products.id"], name=op.f("fk_reviews_product_id_products")
        ),
        sa.ForeignKeyConstraint(
            ["seller_id"], ["sellers.id"], name=op.f("fk_reviews_seller_id_sellers")
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_reviews_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_reviews")),
        sa.UniqueConstraint("order_item_id", name=op.f("uq_reviews_order_item_id")),
    )
    op.create_index(op.f("ix_reviews_hidden_by"), "reviews", ["hidden_by"], unique=False)
    op.create_index(
        "ix_reviews_product_created", "reviews", ["product_id", "created_at", "id"], unique=False
    )
    op.create_index(op.f("ix_reviews_seller_id"), "reviews", ["seller_id"], unique=False)
    op.create_index(op.f("ix_reviews_user_id"), "reviews", ["user_id"], unique=False)
    op.create_table(
        "review_votes",
        sa.Column("review_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["reviews.id"],
            name=op.f("fk_review_votes_review_id_reviews"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_review_votes_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_votes")),
        sa.UniqueConstraint("review_id", "user_id", name=op.f("uq_review_votes_review_id")),
    )
    op.create_index(op.f("ix_review_votes_review_id"), "review_votes", ["review_id"], unique=False)
    op.create_index(op.f("ix_review_votes_user_id"), "review_votes", ["user_id"], unique=False)
    op.add_column("refunds", sa.Column("return_request_id", sa.UUID(), nullable=True))
    op.create_index(
        op.f("ix_refunds_return_request_id"), "refunds", ["return_request_id"], unique=False
    )
    op.create_foreign_key(
        op.f("fk_refunds_return_request_id_return_requests"),
        "refunds",
        "return_requests",
        ["return_request_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_refunds_return_request_id_return_requests"), "refunds", type_="foreignkey"
    )
    op.drop_index(op.f("ix_refunds_return_request_id"), table_name="refunds")
    op.drop_column("refunds", "return_request_id")
    op.drop_index(op.f("ix_review_votes_user_id"), table_name="review_votes")
    op.drop_index(op.f("ix_review_votes_review_id"), table_name="review_votes")
    op.drop_table("review_votes")
    op.drop_index(op.f("ix_reviews_user_id"), table_name="reviews")
    op.drop_index(op.f("ix_reviews_seller_id"), table_name="reviews")
    op.drop_index("ix_reviews_product_created", table_name="reviews")
    op.drop_index(op.f("ix_reviews_hidden_by"), table_name="reviews")
    op.drop_table("reviews")
    op.drop_index(op.f("ix_return_items_return_request_id"), table_name="return_items")
    op.drop_index(op.f("ix_return_items_order_item_id"), table_name="return_items")
    op.drop_table("return_items")
    op.drop_index(op.f("ix_return_requests_user_id"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_status"), table_name="return_requests")
    op.drop_index("ix_return_requests_seller_status", table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_seller_order_id"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_seller_id"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_order_id"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_decided_by"), table_name="return_requests")
    op.drop_index(op.f("ix_return_requests_created_at"), table_name="return_requests")
    op.drop_table("return_requests")
    op.drop_index(op.f("ix_wishlist_items_user_id"), table_name="wishlist_items")
    op.drop_index(op.f("ix_wishlist_items_product_id"), table_name="wishlist_items")
    op.drop_table("wishlist_items")
    op.drop_index(op.f("ix_product_questions_user_id"), table_name="product_questions")
    op.drop_index(op.f("ix_product_questions_seller_id"), table_name="product_questions")
    op.drop_index("ix_product_questions_product", table_name="product_questions")
    op.drop_table("product_questions")
    op.drop_index(op.f("ix_ticket_messages_ticket_id"), table_name="ticket_messages")
    op.drop_index(op.f("ix_ticket_messages_author_id"), table_name="ticket_messages")
    op.drop_table("ticket_messages")
    op.drop_index(op.f("ix_prescription_reviews_reviewer_id"), table_name="prescription_reviews")
    op.drop_index(
        op.f("ix_prescription_reviews_prescription_id"), table_name="prescription_reviews"
    )
    op.drop_table("prescription_reviews")
    op.drop_index(op.f("ix_support_tickets_user_id"), table_name="support_tickets")
    op.drop_index("ix_support_tickets_status", table_name="support_tickets")
    op.drop_index(op.f("ix_support_tickets_assigned_to"), table_name="support_tickets")
    op.drop_table("support_tickets")
    op.drop_index(op.f("ix_prescriptions_user_id"), table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_reviewed_by"), table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_reviewed_at"), table_name="prescriptions")
    op.drop_index("ix_prescriptions_queue", table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_expires_on"), table_name="prescriptions")
    op.drop_table("prescriptions")
    op.execute("DROP SEQUENCE ticket_number_seq")
    op.execute("DROP SEQUENCE return_number_seq")
