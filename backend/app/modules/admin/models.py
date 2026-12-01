"""SQLAlchemy tables for admin: audit_logs.

Phase: 1
"""

import uuid
from typing import Any

from sqlalchemy import Index, PrimaryKeyConstraint, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin
from app.core.partitions import BY_RANGE, MonthlyPartitioned, prepare_new_table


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
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)


prepare_new_table(AuditLog.__table__)  # type: ignore[arg-type]
