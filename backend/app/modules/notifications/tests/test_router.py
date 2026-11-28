"""API tests for notifications.

Phase: 4, 9
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.dependencies import build_notifications_service
from conftest import LoggedIn

URL = "/api/v1/admin/sms-messages"


def test_router_imports() -> None:
    from app.modules.notifications import router

    assert router.router is not None


async def test_an_admin_reads_the_sms_log(admin_user: LoggedIn, db_session: AsyncSession) -> None:
    service = build_notifications_service(db_session)
    message_id = uuid.uuid4()
    await service.sms_started(
        message_id, phone="+8801712345678", template="otp_login", parts=1, provider="http"
    )
    await service.sms_attempted(message_id, status="failed", provider="http", error="refused")
    await db_session.commit()

    page = (await admin_user.client.get(URL, params={"status": "failed"})).json()
    (item,) = page["items"]
    assert item["to_phone"] == "+88017•••••678" and item["error"] == "refused"
    assert "1712345678" not in str(page) and page["next_cursor"] is None
    assert (await admin_user.client.get(URL, params={"status": "sent"})).json()["items"] == []
    assert (await admin_user.client.get(URL, params={"status": "lost"})).status_code == 422
    summary = (await admin_user.client.get(f"{URL}/summary")).json()
    assert summary == {
        "window_minutes": 15,
        "total": 1,
        "failed": 1,
        "failed_percent": 100.0,
        "alert": True,
    }


async def test_only_admins_read_the_sms_log(customer_user: LoggedIn) -> None:
    for url in (URL, f"{URL}/summary"):
        assert (await customer_user.client.get(url)).status_code == 403
