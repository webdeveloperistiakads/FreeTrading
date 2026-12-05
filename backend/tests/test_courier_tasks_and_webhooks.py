"""The courier tasks (booking, cancel, webhook, polling) and the webhook endpoints."""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.couriers.base import CourierUpdate
from app.integrations.couriers.fake import FakeCourier
from app.modules.webhooks.dependencies import build_webhooks_service
from app.workers.tasks import couriers as tasks
from tests.factories.seller import booked, make_world, one, packed

HOOK = "/api/v1/webhooks"


@pytest.fixture
def secrets_set(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "PATHAO_WEBHOOK_SECRET", "p-secret")
    monkeypatch.setattr(settings, "STEADFAST_WEBHOOK_TOKEN", "s-secret")
    monkeypatch.setattr(settings, "REDX_WEBHOOK_SECRET", "r-secret")


@pytest.fixture
def in_test_session(monkeypatch: pytest.MonkeyPatch, db_session: AsyncSession) -> None:
    """Tasks run inside the rolled-back test session."""

    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session
        await db_session.flush()

    monkeypatch.setattr(tasks, "task_session", session)


GOOD = {
    "pathao": ({"X-PATHAO-Signature": "p-secret"}, ""),
    "steadfast": ({"Authorization": "Bearer s-secret"}, ""),
    "redx": ({}, "?token=r-secret"),
}


@pytest.mark.parametrize("provider", list(GOOD))
async def test_right_secret_wrong_secret_bad_body(
    db_client: httpx.AsyncClient,
    db_session: AsyncSession,
    secrets_set: None,
    task_calls: dict[str, list[tuple[object, ...]]],
    provider: str,
) -> None:
    headers, query = GOOD[provider]
    url = f"{HOOK}/{provider}"
    body = json.dumps({"consignment_id": "1", "tracking_number": "1", "status": "delivered"})
    wrong = [
        ({}, ""),
        ({"X-PATHAO-Signature": "nope", "Authorization": "Bearer nope"}, "?token=nope"),
        ({"Authorization": "s-secret", "X-Redx-Secret": "p-secret"}, ""),
    ]
    for bad_headers, bad_query in wrong:
        r = await db_client.post(url + bad_query, content=body, headers=bad_headers)
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_signature"
    assert await one(db_session, "SELECT count(*) FROM webhooks_inbox") == 0
    for junk in ("not json", "[1]", b"\xff\xfe"):
        r = await db_client.post(url + query, content=junk, headers=headers)
        assert r.status_code == 400, junk
    r = await db_client.post(url + query, content="{" + " " * 70_000 + "}", headers=headers)
    assert r.status_code == 400
    for _ in range(2):
        r = await db_client.post(url + query, content=body, headers=headers)
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
    assert await one(db_session, "SELECT count(*) FROM webhooks_inbox") == 1
    stored = str(await one(db_session, "SELECT headers::text FROM webhooks_inbox"))
    assert "secret" not in stored  # the proof is never saved


async def test_an_unset_secret_accepts_nothing(db_client: httpx.AsyncClient) -> None:
    r = await db_client.post(f"{HOOK}/pathao", json={}, headers={"X-PATHAO-Signature": ""})
    assert r.status_code == 401
    r = await db_client.post(f"{HOOK}/redx?token=", json={})
    assert r.status_code == 401


async def test_processing_failures_are_kept(db_session: AsyncSession, secrets_set: None) -> None:
    service = build_webhooks_service(db_session)
    headers = {"X-PATHAO-Signature": "p-secret"}
    await service.receive_courier("pathao", headers, {}, b'{"hello": 1}')
    await service.receive_courier(
        "pathao", headers, {}, b'{"consignment_id": "none", "event": "order.picked"}'
    )
    ids = (
        await db_session.execute(text("SELECT id FROM webhooks_inbox ORDER BY created_at, body"))
    ).scalars()
    for inbox_id in list(ids):
        assert await service.process(inbox_id) == "failed"
    errors = (await db_session.execute(text("SELECT error FROM webhooks_inbox"))).scalars()
    assert all(errors)
    assert await service.waiting(timedelta(seconds=-60)) == []


async def test_booking_task(db_session: AsyncSession, in_test_session: None) -> None:
    world = await make_world(db_session)
    number = await packed(db_session, world)
    from app.modules.shipping.dependencies import build_shipments_service

    shipments = build_shipments_service(db_session)
    await shipments.book(world.context, number, "pathao")
    shipment_id = str(await one(db_session, "SELECT id FROM shipments"))
    FakeCourier.fail_with = "Area not covered"
    assert await tasks.run_booking(shipment_id) == "failed"
    assert await one(db_session, "SELECT error FROM shipments") == "Area not covered"
    FakeCourier.fail_with = None
    await shipments.book(world.context, number, "pathao")
    assert await tasks.run_booking(shipment_id) == "booked"
    assert await tasks.run_booking(shipment_id) == "skipped"
    assert len(FakeCourier.booked) == 1
    parcel = str(await one(db_session, "SELECT seller_order_id FROM shipments"))
    assert await tasks.run_cancel(parcel) is True


async def test_poll_applies_news_and_finds_lost_webhooks(
    db_session: AsyncSession, in_test_session: None, secrets_set: None
) -> None:
    world = await make_world(db_session)
    await booked(db_session, world)
    code = str(await one(db_session, "SELECT tracking_code FROM shipments"))
    await db_session.execute(
        text("UPDATE shipments SET last_update_at = now() - interval '7 hours'")
    )
    assert await tasks.run_poll() == 0  # the courier has nothing to say
    FakeCourier.updates[code] = CourierUpdate(
        status="picked", provider_status="Picked", tracking_code=code
    )
    assert await tasks.run_poll() == 1
    assert await one(db_session, "SELECT status FROM shipments") == "picked"
    # a saved webhook whose task never ran
    consignment = await one(db_session, "SELECT consignment_id FROM shipments")
    await build_webhooks_service(db_session).receive_courier(
        "pathao",
        {"X-PATHAO-Signature": "p-secret"},
        {},
        json.dumps({"consignment_id": consignment, "event": "order.delivered"}).encode(),
    )
    await db_session.execute(
        text("UPDATE webhooks_inbox SET created_at = now() - interval '10 minutes'")
    )
    await tasks.run_poll()
    assert await one(db_session, "SELECT status FROM webhooks_inbox") == "processed"
    assert await one(db_session, "SELECT status FROM shipments") == "delivered"


async def test_review_script(db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import review
    from tests.factories import create_category, create_product, create_seller

    @asynccontextmanager
    async def session() -> AsyncIterator[AsyncSession]:
        yield db_session

    monkeypatch.setattr(review, "task_session", session)
    seller = await create_seller(db_session, "scripted", status="in_review", is_active=False)
    await create_product(
        db_session,
        seller_id=seller,
        category_id=await create_category(db_session, "home"),
        name="Scripted jug",
        status="pending_review",
    )
    assert "active" in await review.run("shop", "scripted", "active", None)
    assert "active" in await review.run("product", "scripted-jug", "active", None)
    with pytest.raises(SystemExit):
        await review.run("product", "missing", "active", None)
