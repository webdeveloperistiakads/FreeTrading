"""Business rule tests for admin."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_context import hash_ip
from app.core.logging import request_id_var
from app.modules.admin.repository import AdminRepository
from app.modules.admin.service import AdminService


async def test_record_audit_writes_who_what_before_after(db_session: AsyncSession) -> None:
    service = AdminService(AdminRepository(db_session))
    actor = uuid.uuid4()
    token = request_id_var.set("req-77")
    try:
        row = await service.record_audit(
            action="payout.approve",
            entity_type="payout",
            entity_id="P-1",
            actor_user_id=actor,
            actor_role="admin",
            before={"status": "pending"},
            after={"status": "approved"},
            ip="203.0.113.5",
        )
    finally:
        request_id_var.reset(token)
    logs = await service.repo.list_audit_logs("payout", "P-1")
    assert logs == [row]
    assert row.actor_user_id == actor
    assert row.before == {"status": "pending"}
    assert row.after == {"status": "approved"}
    # no full address is kept: a salted hash and a rough area
    assert row.ip is None and row.ip_hash == hash_ip("203.0.113.5") and row.ip_area
    assert row.request_id == "req-77"
    assert row.created_at is not None
