"""SQLAlchemy tables for ledger: seller money entries and payouts.

Phase: 6

A shop's balance is never stored: it is always the sum of its entries. Entries are never changed
or removed (the database refuses it); a mistake is corrected by adding an "adjustment" entry.
"""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    DDL,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    event,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

ENTRY_TYPES = (
    "sale",
    "commission",
    "delivery_fee",
    "refund",
    "adjustment",
    "payout",
    "subscription_fee",
)
PAYOUT_STATUSES = ("pending", "processing", "paid", "failed")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class LedgerEntry(IdTimestampMixin, Base):
    __tablename__ = "seller_ledger_entries"
    __table_args__ = (
        CheckConstraint(_one_of("type", ENTRY_TYPES), name="type"),
        Index("ix_ledger_entries_seller_created", "seller_id", "created_at", "id"),
        Index("ix_ledger_entries_seller_available", "seller_id", "available_at"),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False, index=True
    )
    seller_order_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seller_orders.id"), index=True
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    # Positive adds to the shop, negative takes away.
    amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    # Names the thing that caused the entry ("sale:<parcel id>"), so it can only be written once.
    ref: Mapped[str | None] = mapped_column(String(120), unique=True)
    # clock_timestamp: entries written in one transaction still have an order.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )


# The database itself refuses to change or remove a ledger entry.
FORBID_FUNCTION = """
CREATE OR REPLACE FUNCTION forbid_ledger_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'ledger entries are never changed or removed';
END;
$$ LANGUAGE plpgsql
"""
FORBID_TRIGGER = (
    "CREATE TRIGGER ledger_entries_are_final BEFORE UPDATE OR DELETE ON seller_ledger_entries "
    "FOR EACH ROW EXECUTE FUNCTION forbid_ledger_change()"
)
# for databases built from the models (the tests); the migration does the same
event.listen(LedgerEntry.__table__, "after_create", DDL(FORBID_FUNCTION))  # type: ignore[no-untyped-call]
event.listen(LedgerEntry.__table__, "after_create", DDL(FORBID_TRIGGER))  # type: ignore[no-untyped-call]


class Payout(IdTimestampMixin, Base):
    __tablename__ = "payouts"
    __table_args__ = (
        CheckConstraint(_one_of("status", PAYOUT_STATUSES), name="status"),
        CheckConstraint("amount_poisha > 0", name="amount_positive"),
        # one payout per shop per run day, unless that one failed: a second run creates nothing
        Index(
            "uq_payouts_seller_run",
            "seller_id",
            "run_date",
            unique=True,
            postgresql_where=text("status <> 'failed'"),
        ),
        Index("ix_payouts_seller_created", "seller_id", "created_at", "id"),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False, index=True
    )
    amount_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    # Where to pay, as it was when the payout was made.
    account: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="pending", index=True
    )
    run_date: Mapped[date] = mapped_column(Date, nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120))
    failure_reason: Mapped[str | None] = mapped_column(String(300))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False, index=True
    )
