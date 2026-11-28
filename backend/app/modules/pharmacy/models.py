"""SQLAlchemy tables for pharmacy: prescriptions and every decision taken on them.

Phase: 7
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

PRESCRIPTION_STATUSES = ("pending", "approved", "rejected", "expired")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Prescription(IdTimestampMixin, Base):
    __tablename__ = "prescriptions"
    __table_args__ = (
        CheckConstraint(_one_of("status", PRESCRIPTION_STATUSES), name="status"),
        CheckConstraint(
            "status <> 'approved' OR expires_on IS NOT NULL", name="approved_has_expiry"
        ),
        Index("ix_prescriptions_queue", "status", "created_at"),
        Index("ix_prescriptions_user_created", "user_id", "created_at", "id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    # In the PRIVATE bucket. Further pages of the same prescription are in extra_keys.
    file_key: Mapped[str] = mapped_column(String(255), nullable=False)
    extra_keys: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    file_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default="pending")
    patient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str] = mapped_column(String(500), nullable=False, server_default="")
    doctor_name: Mapped[str | None] = mapped_column(String(120))
    issued_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date, index=True)
    # Empty: any prescription medicine. Else only these products.
    allowed_product_ids: Mapped[list[str] | None] = mapped_column(JSONB)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    rejection_reason: Mapped[str | None] = mapped_column(String(300))
    # Set when the files were removed (2 years after the prescription ended).
    files_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp(), nullable=False
    )


class PrescriptionReview(IdTimestampMixin, Base):
    """History: one row for every decision."""

    __tablename__ = "prescription_reviews"
    __table_args__ = (
        CheckConstraint("decision IN ('approved', 'rejected', 'expired')", name="decision"),
    )

    prescription_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prescriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    decision: Mapped[str] = mapped_column(String(10), nullable=False)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    reason: Mapped[str | None] = mapped_column(String(300))
    expires_on: Mapped[date | None] = mapped_column(Date)
