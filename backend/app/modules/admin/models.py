"""SQLAlchemy tables for admin: audit_logs, staff_members, staff_permission_overrides.

Phase: 1, admin 1
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DDL,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table
from app.core.staff_guards import (
    AUDIT_GUARD,
    AUDIT_GUARD_TRIGGER,
    KEEP_AN_OWNER,
    KEEP_AN_OWNER_TRIGGER,
    OWNER_ACCOUNT,
    OWNER_ACCOUNT_TRIGGER,
)


class AuditLog(MonthlyPartitioned, IdTimestampMixin, Base):
    """Who did what, with before and after. Written for admin and seller money actions."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_created", "created_at", "id"),
        PrimaryKeyConstraint("id", "created_at"),
        BY_RANGE,
    )

    # No foreign key: audit rows must outlive the user. users table arrives in Phase 2.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    actor_role: Mapped[str | None] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # who it was by name at that moment, and why
    actor_name: Mapped[str | None] = mapped_column(String(120))
    reason: Mapped[str | None] = mapped_column(String(500))
    # `ip` holds a full address only in rows written before admin phase 1
    ip: Mapped[str | None] = mapped_column(String(64))
    ip_area: Mapped[str | None] = mapped_column(String(80))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    device: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)


prepare_new_table(AuditLog.__table__)  # type: ignore[arg-type]
for _statement in (AUDIT_GUARD, AUDIT_GUARD_TRIGGER):
    event.listen(AuditLog.__table__, "after_create", DDL(_statement))  # type: ignore[no-untyped-call]


STAFF_ROLES = "'owner', 'co_admin', 'operations', 'finance', 'support', 'pharmacist'"


class StaffMember(IdTimestampMixin, Base):
    """The staff side of a user account. The old role column (user_roles) keeps working."""

    __tablename__ = "staff_members"
    __table_args__ = (
        CheckConstraint(f"role IN ({STAFF_ROLES})", name="role"),
        CheckConstraint("status IN ('invited', 'active', 'disabled', 'deleted')", name="status"),
        # at most one active owner; migration 0025 also forbids losing the last one
        Index(
            "uq_staff_members_one_owner",
            text("(true)"),
            unique=True,
            postgresql_where=text("role = 'owner' AND status = 'active'"),
        ),
        # what the team list filters and sorts on
        Index("ix_staff_members_role", "role"),
        Index("ix_staff_members_status", "status"),
        Index("ix_staff_members_last_sign_in", "last_sign_in_at", "id"),
        Index("ix_staff_members_created", "created_at", "id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, unique=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="active", default="active"
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    disabled_reason: Mapped[str | None] = mapped_column(String(500))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sign_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sign_in_device: Mapped[str | None] = mapped_column(String(80))
    last_sign_in_area: Mapped[str | None] = mapped_column(String(80))
    # only a flag for now; admin phase 2 builds two factor sign in
    must_set_up_2fa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true(), default=True
    )


class StaffPermissionOverride(IdTimestampMixin, Base):
    """One extra or removed permission of one person."""

    __tablename__ = "staff_permission_overrides"
    __table_args__ = (
        UniqueConstraint("staff_id", "permission_key", name="uq_staff_permission_overrides_key"),
        CheckConstraint("level IN ('view', 'edit', 'approve', 'none')", name="level"),
    )

    staff_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("staff_members.id", ondelete="CASCADE"), nullable=False
    )
    permission_key: Mapped[str] = mapped_column(String(30), nullable=False)
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


# databases built from the models (the tests) get the same guards as migration 0025
for _statement in (KEEP_AN_OWNER, KEEP_AN_OWNER_TRIGGER, OWNER_ACCOUNT, OWNER_ACCOUNT_TRIGGER):
    event.listen(StaffMember.__table__, "after_create", DDL(_statement))  # type: ignore[no-untyped-call]
