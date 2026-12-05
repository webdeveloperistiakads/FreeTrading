"""Business rule tests for webhooks."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.webhooks.repository import WebhooksRepository
from app.modules.webhooks.service import WebhooksService, clean_headers


def _service(session: AsyncSession) -> WebhooksService:
    return WebhooksService(WebhooksRepository(session))


def test_clean_headers_drops_credentials_and_lowercases() -> None:
    assert clean_headers({"Authorization": "x", "Cookie": "y", "X-Signature": "abc"}) == {
        "x-signature": "abc"
    }


async def test_stores_first_event_and_ignores_duplicate(db_session: AsyncSession) -> None:
    service = _service(db_session)
    args = {"provider": "pathao", "event_id": "evt-1", "headers": {"X-Sig": "1"}, "body": "{}"}
    first = await service.receive(**args, signature_ok=True)  # type: ignore[arg-type]
    duplicate = await service.receive(**args, signature_ok=True)  # type: ignore[arg-type]
    assert first is not None and first.status == "received"
    assert duplicate is None
    other = await service.receive(**{**args, "provider": "redx"}, signature_ok=True)  # type: ignore[arg-type]
    assert other is not None  # same event id, different provider


async def test_bad_signature_is_stored_but_never_pending(db_session: AsyncSession) -> None:
    service = _service(db_session)
    bad = await service.receive(
        provider="redx", event_id="e9", headers={}, body="{}", signature_ok=False
    )
    good = await service.receive(
        provider="redx", event_id="e10", headers={}, body="{}", signature_ok=True
    )
    assert bad is not None and good is not None
    assert await service.repo.list_pending() == [good]


async def test_processed_and_failed(db_session: AsyncSession) -> None:
    service = _service(db_session)
    row = await service.receive(
        provider="steadfast", event_id="e1", headers={}, body="{}", signature_ok=True
    )
    assert row is not None
    await service.mark_failed(row.id, "boom")
    assert (row.status, row.attempts, row.error) == ("failed", 1, "boom")
    await service.mark_processed(row.id)
    assert (row.status, row.attempts, row.error) == ("processed", 2, None)
    assert row.processed_at is not None
    await service.mark_processed(uuid.uuid4())  # unknown id is ignored
