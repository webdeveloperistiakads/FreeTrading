"""All database queries for admin.

Phase: 1
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.models import AuditLog


class AdminRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_audit_log(self, **values: Any) -> AuditLog:
        row = AuditLog(**values)
        self.session.add(row)
        await self.session.flush()
        return row

    async def list_audit_logs(self, entity_type: str, entity_id: str) -> list[AuditLog]:
        query = (
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
            .order_by(AuditLog.created_at.desc())
        )
        return list((await self.session.execute(query)).scalars())

    async def get_audit_log(self, audit_id: uuid.UUID) -> AuditLog | None:
        return await self.session.get(AuditLog, audit_id)

    async def search_audit_logs(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        entity_type: str | None,
        entity_id: str | None,
        action: str | None,
        since: datetime | None,
        until: datetime | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[AuditLog]:
        query = select(AuditLog)
        if actor_user_id:
            query = query.where(AuditLog.actor_user_id == actor_user_id)
        if entity_type:
            query = query.where(AuditLog.entity_type == entity_type)
        if entity_id:
            query = query.where(AuditLog.entity_id == entity_id)
        if action:
            query = query.where(AuditLog.action == action)
        if since:
            query = query.where(AuditLog.created_at >= since)
        if until:
            query = query.where(AuditLog.created_at < until)
        if after:
            query = query.where(tuple_(AuditLog.created_at, AuditLog.id) < tuple_(*after))
        query = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())
