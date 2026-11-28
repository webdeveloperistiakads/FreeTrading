"""SQLAlchemy tables for engagement: wishlist, reviews, review votes, product questions.

Phase: 7
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


def _fk(target: str, index: bool = False) -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target), nullable=False, index=index)


class WishlistItem(IdTimestampMixin, Base):
    __tablename__ = "wishlist_items"
    __table_args__ = (UniqueConstraint("user_id", "product_id"),)

    user_id: Mapped[uuid.UUID] = _fk("users.id", index=True)
    product_id: Mapped[uuid.UUID] = _fk("products.id", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )


class Review(IdTimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating"),
        # one review for each delivered order item
        UniqueConstraint("order_item_id"),
        Index("ix_reviews_product_created", "product_id", "created_at", "id"),
        Index("ix_reviews_created", "created_at", "id"),
        Index("ix_reviews_seller_created", "seller_id", "created_at", "id"),
    )

    product_id: Mapped[uuid.UUID] = _fk("products.id")
    seller_id: Mapped[uuid.UUID] = _fk("sellers.id", index=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id", index=True)
    order_item_id: Mapped[uuid.UUID] = _fk("order_items.id")
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    body: Mapped[str] = mapped_column(String(2000), nullable=False, server_default="")
    # Public picture keys.
    photo_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    verified_buyer: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    helpful_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    seller_reply: Mapped[str | None] = mapped_column(String(1000))
    seller_replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    hidden_reason: Mapped[str | None] = mapped_column(String(300))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )


class ReviewVote(IdTimestampMixin, Base):
    """Somebody found a review helpful (once per person)."""

    __tablename__ = "review_votes"
    __table_args__ = (UniqueConstraint("review_id", "user_id"),)

    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("reviews.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = _fk("users.id", index=True)


class Question(IdTimestampMixin, Base):
    __tablename__ = "product_questions"
    __table_args__ = (
        Index("ix_product_questions_product", "product_id", "created_at", "id"),
        Index("ix_product_questions_seller_created", "seller_id", "created_at", "id"),
    )

    product_id: Mapped[uuid.UUID] = _fk("products.id")
    seller_id: Mapped[uuid.UUID] = _fk("sellers.id", index=True)
    user_id: Mapped[uuid.UUID] = _fk("users.id", index=True)
    body: Mapped[str] = mapped_column(String(500), nullable=False)
    answer: Mapped[str | None] = mapped_column(String(1000))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )
