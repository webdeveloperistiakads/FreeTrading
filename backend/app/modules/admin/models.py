"""SQLAlchemy tables for admin: audit_logs and everything about staff accounts.

Phase: 1, admin 1, admin 2
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DDL,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    event,
    false,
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
    # false once the authenticator app is set up
    must_set_up_2fa: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true(), default=True
    )
    # the authenticator secret, encrypted (core/totp.py). In use only once confirmed.
    totp_secret_enc: Mapped[str | None] = mapped_column(Text)
    totp_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    totp_last_step: Mapped[int | None] = mapped_column(BigInteger)
    failed_attempts: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="0", default=0
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # set when the email and phone of a deleted account were given free again
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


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


def _staff_key(*, index: bool = True) -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        ForeignKey("staff_members.id", ondelete="CASCADE"),
        nullable=False,
        index=index,
    )


class StaffInvite(IdTimestampMixin, Base):
    """A one time link. Only the hash of its token is kept."""

    __tablename__ = "staff_invites"

    staff_id: Mapped[uuid.UUID] = _staff_key()
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffRecoveryCode(IdTimestampMixin, Base):
    __tablename__ = "staff_recovery_codes"

    staff_id: Mapped[uuid.UUID] = _staff_key()
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StaffSession(IdTimestampMixin, Base):
    """A signed in member of staff, kept on the server. The cookie holds a random token; only
    its hash is here. kind: full, password (waiting for the code) or enrol (may only set up the
    authenticator app)."""

    __tablename__ = "staff_sessions"
    __table_args__ = (
        CheckConstraint("kind IN ('full', 'password', 'enrol')", name="kind"),
        Index("ix_staff_sessions_user", "user_id", "revoked_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idle_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    stepped_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    ip_area: Mapped[str | None] = mapped_column(String(80))
    device: Mapped[str | None] = mapped_column(String(80))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(30))


class StaffSignInAttempt(IdTimestampMixin, Base):
    """Every try at a password or a code, kept for 180 days."""

    __tablename__ = "staff_sign_in_attempts"
    __table_args__ = (
        Index("ix_staff_sign_in_attempts_created", "created_at"),
        Index("ix_staff_sign_in_attempts_user", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    step: Mapped[str] = mapped_column(String(10), nullable=False)
    result: Mapped[str] = mapped_column(String(12), nullable=False)
    ip_area: Mapped[str | None] = mapped_column(String(80))
    ip_hash: Mapped[str | None] = mapped_column(String(64))
    device: Mapped[str | None] = mapped_column(String(80))


class StaffSettings(IdTimestampMixin, Base):
    """One row, made when the owner first changes something."""

    __tablename__ = "staff_settings"
    __table_args__ = (
        CheckConstraint("idle_minutes BETWEEN 10 AND 120", name="idle"),
        CheckConstraint("absolute_hours BETWEEN 1 AND 24", name="absolute"),
        Index("uq_staff_settings_one_row", text("(true)"), unique=True),
    )

    idle_minutes: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    absolute_hours: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )


class AdminAccess(IdTimestampMixin, Base):
    """One row: the private addresses of the admin and whether the office allow-list is on."""

    __tablename__ = "admin_access"
    __table_args__ = (Index("uq_admin_access_one_row", text("(true)"), unique=True),)

    admin_path: Mapped[str] = mapped_column(String(64), nullable=False)
    api_prefix: Mapped[str] = mapped_column(String(64), nullable=False)
    changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # nobody: the server console
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    # the session that changed it is the one that needs no notice
    changed_session_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    allowlist_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), default=False
    )


class AdminAllowlistEntry(IdTimestampMixin, Base):
    """One office address or range. Removed entries stay, marked."""

    __tablename__ = "admin_allowlist_entries"
    __table_args__ = (
        Index(
            "uq_admin_allowlist_entries_live",
            "cidr",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    cidr: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False, server_default="", default="")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )


class StaffOwnershipCode(IdTimestampMixin, Base):
    """The six digit code that hands the ownership over, bound to the session that asked."""

    __tablename__ = "staff_ownership_codes"

    staff_id: Mapped[uuid.UUID] = _staff_key()
    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="0", default=0
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# databases built from the models (the tests) get the same guards as migration 0025
for _statement in (KEEP_AN_OWNER, KEEP_AN_OWNER_TRIGGER, OWNER_ACCOUNT, OWNER_ACCOUNT_TRIGGER):
    event.listen(StaffMember.__table__, "after_create", DDL(_statement))  # type: ignore[no-untyped-call]
