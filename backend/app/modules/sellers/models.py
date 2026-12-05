"""SQLAlchemy tables for sellers: shops, members, KYC and payout accounts.

Phase: 3 (the shop card that products point to), 5 (the Seller Center)

A shop's public products show only while is_active, which is true exactly when status is "active".
Shops loaded by the seed script have no owner.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    false,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

SELLER_STATUSES = ("pending_kyc", "in_review", "active", "suspended", "rejected")
MEMBER_ROLES = ("owner", "staff")
KYC_STATUSES = ("draft", "in_review", "approved", "rejected")
PAYOUT_TYPES = ("bkash", "nagad", "bank")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Seller(IdTimestampMixin, Base):
    __tablename__ = "sellers"
    __table_args__ = (
        CheckConstraint("commission_bps >= 0 AND commission_bps <= 10000", name="commission_rate"),
        CheckConstraint(_one_of("status", SELLER_STATUSES), name="status"),
    )

    # "shop_name" in the API
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="pending_kyc", index=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    phone: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str | None] = mapped_column(String(255))
    district: Mapped[str | None] = mapped_column(String(80))
    logo_key: Mapped[str | None] = mapped_column(String(255))
    banner_key: Mapped[str | None] = mapped_column(String(255))
    # where couriers pick parcels up
    pickup_name: Mapped[str | None] = mapped_column(String(120))
    pickup_phone: Mapped[str | None] = mapped_column(String(16))
    pickup_district: Mapped[str | None] = mapped_column(String(80))
    pickup_area: Mapped[str | None] = mapped_column(String(80))
    pickup_address: Mapped[str | None] = mapped_column(String(255))
    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seller_plans.id"), index=True
    )
    # basis points: 1000 = 10 percent. Empty: the plan's rate, then COMMISSION_RATE_BPS. Unused while plans are off.
    commission_bps: Mapped[int | None] = mapped_column(Integer)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true(), index=True
    )
    # Parcels the numbers below were worked out from (0: no real orders yet).
    stats_orders: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    rating_avg: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, server_default="0")
    positive_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    ships_in_48h_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    return_rate_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class SellerMember(IdTimestampMixin, Base):
    """Who works in a shop. One person belongs to at most one shop."""

    __tablename__ = "seller_members"
    __table_args__ = (CheckConstraint(_one_of("role", MEMBER_ROLES), name="role"),)

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True, index=True
    )
    role: Mapped[str] = mapped_column(String(8), nullable=False)
    # {"products": bool, "orders": bool, "money": bool}; an owner may do everything.
    permissions: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )


class SellerKyc(IdTimestampMixin, Base):
    __tablename__ = "seller_kyc"
    __table_args__ = (CheckConstraint(_one_of("status", KYC_STATUSES), name="status"),)

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sellers.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    nid_number: Mapped[str | None] = mapped_column(String(17))
    nid_front_key: Mapped[str | None] = mapped_column(String(255))
    nid_back_key: Mapped[str | None] = mapped_column(String(255))
    trade_licence_number: Mapped[str | None] = mapped_column(String(60))
    trade_licence_key: Mapped[str | None] = mapped_column(String(255))
    tin: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="draft", index=True
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class SellerPayoutAccount(IdTimestampMixin, Base):
    __tablename__ = "seller_payout_accounts"
    __table_args__ = (
        CheckConstraint(_one_of("type", PAYOUT_TYPES), name="type"),
        # One default account per shop (removed accounts do not count).
        Index(
            "uq_seller_payout_accounts_one_default",
            "seller_id",
            unique=True,
            postgresql_where=text("is_default AND deleted_at IS NULL"),
        ),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(8), nullable=False)
    account_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_number: Mapped[str] = mapped_column(String(34), nullable=False)
    bank_name: Mapped[str | None] = mapped_column(String(120))
    branch: Mapped[str | None] = mapped_column(String(120))
    routing_number: Mapped[str | None] = mapped_column(String(9))
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


SUBSCRIPTION_STATUSES = ("active", "ended", "expired")


class SellerPlan(IdTimestampMixin, Base):
    __tablename__ = "seller_plans"
    __table_args__ = (
        CheckConstraint("monthly_fee_poisha >= 0", name="fee_not_negative"),
        CheckConstraint("commission_bps >= 0 AND commission_bps <= 10000", name="commission"),
    )

    name: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)
    monthly_fee_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    commission_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    # Empty: no limit.
    product_limit: Mapped[int | None] = mapped_column(Integer)
    # What the plans page shows: {"tagline", "badge", "included": [], "excluded": []}
    features: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())


class SellerSubscription(IdTimestampMixin, Base):
    __tablename__ = "seller_subscriptions"
    __table_args__ = (
        CheckConstraint(_one_of("status", SUBSCRIPTION_STATUSES), name="status"),
        # a shop is on one plan at a time
        Index(
            "uq_seller_subscriptions_active",
            "seller_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    seller_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sellers.id"), nullable=False, index=True
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seller_plans.id"), nullable=False, index=True
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # The end of the month that is paid for.
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(8), nullable=False, server_default="active")
