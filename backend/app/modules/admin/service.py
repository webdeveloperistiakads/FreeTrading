"""Business rules for admin; the only place other modules may call.

Phase: 1
"""

import uuid
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.core.logging import request_id_var
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.modules.admin.models import AuditLog
from app.modules.admin.repository import AdminRepository
from app.modules.admin.schemas import AuditLogOut


class AdminService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: AdminRepository) -> None:
        self.repo = repo

    async def record_audit(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        actor_user_id: uuid.UUID | None = None,
        actor_role: str | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """Write one audit row inside the caller's transaction (same commit as the change)."""
        return await self.repo.add_audit_log(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            before=before,
            after=after,
            ip=ip,
            user_agent=user_agent,
            request_id=request_id_var.get(),
        )

    async def audit_page(
        self,
        *,
        actor_user_id: uuid.UUID | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        action: str | None = None,
        since: date | None = None,
        until: date | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> CursorPage[AuditLogOut]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.search_audit_logs(
            actor_user_id=actor_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            since=day_start(since) if since else None,
            until=day_start(until + timedelta(days=1)) if until else None,
            after=after,
            limit=limit + 1,
        )
        page = rows[:limit]
        more = len(rows) > limit
        return CursorPage(
            items=[AuditLogOut.model_validate(r, from_attributes=True) for r in page],
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )


def day_start(day: date) -> datetime:
    """Midnight of a day in the shop's time zone."""
    zone = ZoneInfo(get_settings().TIMEZONE)
    return datetime(day.year, day.month, day.day, tzinfo=zone)
