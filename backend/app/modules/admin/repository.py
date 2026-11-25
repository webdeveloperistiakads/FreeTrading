"""All database queries for admin.

Phase: 1
"""

import uuid
from typing import Any

from sqlalchemy import select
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
