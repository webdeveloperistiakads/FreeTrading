"""Business rules for admin; the only place other modules may call.

Phase: 1
"""

import csv
import io
import json
import uuid
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.audit_context import area_of, changed, device_of, hash_ip, masked, request_actor
from app.core.config import get_settings
from app.core.logging import request_id_var
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.modules.admin.models import AuditLog
from app.modules.admin.repository import AdminRepository
from app.modules.admin.schemas import AuditLogOut, Staff

REVEAL = "data.reveal"
EXPORT_ROWS = 10_000


def safe_cell(value: object) -> str:
    """A cell that a spreadsheet will not run as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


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
        actor_name: str | None = None,
        reason: str | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """The one way an audit row is written: inside the caller's transaction (same commit as
        the change), with only the changed fields, sensitive values masked, and no full address."""
        seen = request_actor.get()
        if seen is not None and seen.user_id == actor_user_id:
            actor_name = actor_name or seen.name
            ip = ip or seen.ip
            user_agent = user_agent or seen.user_agent
        if reason is None and after and isinstance(after.get("reason"), str):
            reason = after["reason"]
        before, after = changed(before, after)
        return await self.repo.add_audit_log(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            actor_name=actor_name[:120] if actor_name else None,
            reason=reason[:500] if reason else None,
            before=masked(before),
            after=masked(after),
            ip_area=area_of(ip) if ip else None,
            ip_hash=hash_ip(ip) if ip else None,
            device=device_of(user_agent),
            request_id=request_id_var.get(),
        )

    async def record_reveal(
        self, *, staff: Staff, entity_type: str, entity_id: str, field: str, reason: str
    ) -> AuditLog:
        """Showing a value that is normally masked is an action of its own."""
        return await self.record_audit(
            action=REVEAL,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            reason=reason,
            after={"field": field},
            ip=staff.ip,
        )

    async def audit_export(
        self,
        staff: Staff,
        *,
        actor_user_id: uuid.UUID | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        action: str | None = None,
        since: date | None = None,
        until: date | None = None,
    ) -> str:
        """The rows the list shows, newest first, as CSV (at most EXPORT_ROWS of them). Taking
        the log out of the system is written to the log."""
        rows = await self.repo.search_audit_logs(
            actor_user_id=actor_user_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            since=day_start(since) if since else None,
            until=day_start(until + timedelta(days=1)) if until else None,
            after=None,
            limit=EXPORT_ROWS,
        )
        zone = ZoneInfo(get_settings().TIMEZONE)
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(
            ["time", "who", "role", "action", "target_type", "target", "reason", "before",
             "after", "area", "device", "request_id"]
        )  # fmt: skip
        for row in rows:
            writer.writerow(
                [
                    safe_cell(value)
                    for value in (
                        row.created_at.astimezone(zone).isoformat(timespec="seconds"),
                        row.actor_name or row.actor_user_id,
                        row.actor_role,
                        row.action,
                        row.entity_type,
                        row.entity_id,
                        row.reason,
                        json.dumps(row.before, ensure_ascii=False) if row.before else "",
                        json.dumps(row.after, ensure_ascii=False) if row.after else "",
                        row.ip_area,
                        row.device,
                        row.request_id,
                    )
                ]
            )
        await self.record_audit(
            action="audit.export",
            entity_type="audit_log",
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            after={
                "rows": len(rows),
                "actor": str(actor_user_id) if actor_user_id else None,
                "action": action,
                "target_type": entity_type,
                "from": since.isoformat() if since else None,
                "to": until.isoformat() if until else None,
            },
            ip=staff.ip,
        )
        return out.getvalue()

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
