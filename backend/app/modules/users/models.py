"""SQLAlchemy tables for users: users, user_roles, addresses.

Phase: 2
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    cast,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, IdTimestampMixin


class User(IdTimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # the admin search by part of a name or of a phone (the e-mail index is below)
        Index(
            "ix_users_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
        Index(
            "ix_users_phone_trgm",
            "phone",
            postgresql_using="gin",
            postgresql_ops={"phone": "gin_trgm_ops"},
        ),
        CheckConstraint("theme_pref IN ('light', 'dark', 'system')", name="theme_pref"),
        CheckConstraint("status IN ('active', 'blocked')", name="status"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # E.164. Empty only for accounts created with Google that have not added a phone yet.
    phone: Mapped[str | None] = mapped_column(String(16), unique=True)
    email: Mapped[str | None] = mapped_column(CITEXT, unique=True)
    password_hash: Mapped[str | None] = mapped_column(Text)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    marketing_sms: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), default=False
    )
    theme_pref: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="dark", default="dark"
    )
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="active", default="active"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    roles: Mapped[list["UserRole"]] = relationship(
        lazy="selectin", cascade="all, delete-orphan", order_by="UserRole.role"
    )

    @property
    def role_names(self) -> list[str]:
        return [r.role for r in self.roles]


# citext has no trigram operators: the index and the search both use the address as text
Index(
    "ix_users_email_trgm",
    cast(User.email, Text).label("email_text"),
    postgresql_using="gin",
    postgresql_ops={"email_text": "gin_trgm_ops"},
)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Address(IdTimestampMixin, Base):
    __tablename__ = "addresses"
    __table_args__ = (
        # One default address per person (deleted addresses do not count).
        Index(
            "uq_addresses_one_default",
            "user_id",
            unique=True,
            postgresql_where=text("is_default AND deleted_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(40), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(16), nullable=False)
    division_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("divisions.id"), nullable=False, index=True
    )
    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id"), nullable=False, index=True
    )
    upazila_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("upazilas.id"), index=True
    )
    area: Mapped[str] = mapped_column(String(80), nullable=False)
    address_line: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), default=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
