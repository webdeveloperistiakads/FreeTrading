"""Business rules for admin; the only place other modules may call.

Phase: 1
"""

import uuid
from typing import Any

from app.core.logging import request_id_var
from app.modules.admin.models import AuditLog
from app.modules.admin.repository import AdminRepository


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
