"""Online payments: attempts, the unpaid order's deadline and the problems list.

Revision ID: 0014
Revises: 0013

Only adds and widens, so the previous release keeps working on this schema.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

STATUSES = "'pending', 'collected', 'paid', 'failed', 'cancelled', 'expired', 'review', 'refunded'"
KINDS = (
    "'amount_mismatch', 'paid_after_cancel', 'paid_twice', 'refund_due', 'missing_here', "
    "'missing_there', 'refund_mismatch', 'unknown_payment'"
)


def _now(name: str) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def _uuid(name: str, *args: object, **kwargs: object) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, postgresql.UUID(as_uuid=True), *args, **kwargs)  # type: ignore[arg-type]


def _check(table: str, name: str, condition: str) -> None:
    op.drop_constraint(op.f(f"ck_{table}_{name}"), table, type_="check")
    op.create_check_constraint(op.f(f"ck_{table}_{name}"), table, condition)


def upgrade() -> None:
    _check("orders", "payment_method", "payment_method IN ('cod', 'bkash', 'nagad')")
    op.add_column("orders", sa.Column("pay_by", sa.DateTime(timezone=True)))
    op.create_index(
        "ix_orders_unpaid_pay_by",
        "orders",
        ["pay_by"],
        postgresql_where=sa.text("pay_by IS NOT NULL AND payment_status = 'unpaid'"),
    )

    _check("payments", "status", f"status IN ({STATUSES})")
    op.add_column("payments", sa.Column("provider", sa.String(10)))
    op.add_column("payments", sa.Column("provider_payment_id", sa.String(128)))
    op.add_column("payments", sa.Column("redirect_url", sa.String(1000)))
    op.add_column("payments", sa.Column("paid_poisha", sa.BigInteger()))
    op.add_column(
        "payments",
        sa.Column("refunded_poisha", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.add_column("payments", sa.Column("paid_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        op.f("ck_payments_refunded_not_negative"), "payments", "refunded_poisha >= 0"
    )
    op.create_unique_constraint(
        "uq_payments_provider_payment_id", "payments", ["provider_payment_id"]
    )

    op.create_table(
        "payment_problems",
        _uuid("id", server_default=sa.text("gen_random_uuid()")),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("ref", sa.String(160), nullable=False),
        _uuid("order_id"),
        _uuid("payment_id"),
        sa.Column("method", sa.String(8)),
        sa.Column("provider_payment_id", sa.String(128)),
        sa.Column("expected_poisha", sa.BigInteger()),
        sa.Column("actual_poisha", sa.BigInteger()),
        sa.Column("refund_poisha", sa.BigInteger()),
        sa.Column("detail", sa.String(300), nullable=False),
        sa.Column("status", sa.String(8), nullable=False, server_default="open"),
        _uuid("reviewed_by"),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("note", sa.String(300)),
        sa.Column("refund_reference", sa.String(128)),
        _now("created_at"),
        _now("updated_at"),
        sa.PrimaryKeyConstraint("id", name="pk_payment_problems"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name="fk_payment_problems_order_id_orders",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["payment_id"],
            ["payments.id"],
            name="fk_payment_problems_payment_id_payments",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"], ["users.id"], name="fk_payment_problems_reviewed_by_users"
        ),
        sa.UniqueConstraint("kind", "ref", name="uq_payment_problems_kind_ref"),
        sa.CheckConstraint(f"kind IN ({KINDS})", name=op.f("ck_payment_problems_kind")),
        sa.CheckConstraint(
            "status IN ('open', 'reviewed')", name=op.f("ck_payment_problems_status")
        ),
    )
    for column in ("order_id", "payment_id", "reviewed_by"):
        op.create_index(f"ix_payment_problems_{column}", "payment_problems", [column])
    op.create_index(
        "ix_payment_problems_status_created",
        "payment_problems",
        ["status", "created_at", "id"],
    )


def downgrade() -> None:
    """Development only: fails if online payments exist."""
    op.drop_table("payment_problems")
    op.drop_constraint("uq_payments_provider_payment_id", "payments", type_="unique")
    op.drop_constraint(op.f("ck_payments_refunded_not_negative"), "payments", type_="check")
    for column in (
        "paid_at",
        "refunded_poisha",
        "paid_poisha",
        "redirect_url",
        "provider_payment_id",
        "provider",
    ):
        op.drop_column("payments", column)
    _check("payments", "status", "status IN ('pending', 'collected', 'failed', 'refunded')")
    op.drop_index("ix_orders_unpaid_pay_by", "orders")
    op.drop_column("orders", "pay_by")
    _check("orders", "payment_method", "payment_method IN ('cod')")
