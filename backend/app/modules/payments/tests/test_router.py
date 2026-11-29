"""The payment endpoints, callbacks, the pretend pay page and the timed jobs.

Phase: 10
"""

import json
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.webhooks.dependencies import build_webhooks_service
from conftest import LoggedIn
from tests.factories.checkout import fill, idempotency, make_buyer
from tests.factories.payments import decide, switch_on

API = "/api/v1"


async def count(session: AsyncSession, query: str) -> Any:
    return await session.scalar(text(query))


async def place(user: LoggedIn, session: AsyncSession, method: str) -> httpx.Response:
    buyer = await make_buyer(session, user.user.id)
    await fill(session, buyer)
    quote = await user.client.post(
        f"{API}/checkout/quote", json={"address_id": str(buyer.address_id)}
    )
    return await user.client.post(
        f"{API}/checkout/place",
        json={
            "address_id": str(buyer.address_id),
            "expected_total_poisha": quote.json()["total_poisha"],
            "payment_method": method,
        },
        headers=idempotency(),
    )


async def test_switched_off_nothing_online_exists(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    http = customer_user.client
    assert (await http.get(f"{API}/site-info")).json()["online_payment_methods"] == []
    for response in (
        await place(customer_user, db_session, "bkash"),
        await http.post(f"{API}/payments/FT-261129-0001/return"),
        await http.post(f"{API}/payments/FT-261129-0001/retry"),
        await http.post(f"{API}/webhooks/payments/bkash", json={"paymentID": "x"}),
        await http.get(f"{API}/webhooks/fake-pay/x"),
        await http.post(f"{API}/webhooks/fake-pay/x", data={"action": "pay"}),
    ):
        assert response.status_code == 404, response.text
        assert response.json()["error"]["code"] == "payment_method_unavailable"
    assert await count(db_session, "SELECT count(*) FROM orders") == 0


async def test_cash_on_delivery_answers_as_before(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    placed = await place(customer_user, db_session, "cod")
    assert placed.status_code == 201, placed.text
    assert (placed.json()["payment_method"], placed.json()["redirect_url"]) == ("cod", None)
    assert await count(db_session, "SELECT pay_by FROM orders") is None


async def test_pay_in_the_browser(
    customer_user: LoggedIn,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    from app.event_handlers import register_all

    switch_on(monkeypatch)
    register_all()
    http = customer_user.client
    assert (await http.get(f"{API}/site-info")).json()["online_payment_methods"] == [
        "bkash",
        "nagad",
    ]
    placed = (await place(customer_user, db_session, "bkash")).json()
    number, url = placed["order_number"], placed["redirect_url"]
    path = url.removeprefix(get_settings().API_BASE_URL)
    page = await http.get(path)
    assert page.status_code == 200 and "No real money moves" in page.text
    assert number in page.text and "Tk 1,250" in page.text
    # the pretend page needs no CSRF token: it is another company's page
    http.event_hooks["request"].clear()
    back = await http.post(path, data={"action": "pay_twice"})
    assert back.status_code == 303, back.text
    assert back.headers["location"].startswith(
        f"{get_settings().FRONTEND_URL}/order/payment/{number}?"
    )
    # the callback was sent twice and kept once; its task is what asks the company
    assert await count(db_session, "SELECT count(*) FROM webhooks_inbox") == 1
    assert len(task_calls["webhooks"]) == 1
    assert await count(db_session, "SELECT payment_status FROM orders") == "unpaid"
    inbox = uuid.UUID(str(task_calls["webhooks"][0][0]))
    service = build_webhooks_service(db_session)
    assert await service.process(inbox) == "processed"
    assert await service.process(inbox) == "skipped"
    assert await count(db_session, "SELECT payment_status FROM orders") == "paid"


async def test_the_return_page_and_pay_again(
    customer_user: LoggedIn, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    switch_on(monkeypatch)
    http = customer_user.client
    placed = (await place(customer_user, db_session, "nagad")).json()
    number = placed["order_number"]
    pid = placed["redirect_url"].rsplit("/", 1)[1]
    # lying in the address changes nothing
    forged = await http.post(f"{API}/payments/{number}/return?status=paid")
    assert forged.json()["state"] == "waiting"
    await decide(pid, "failed")
    state = (await http.post(f"{API}/payments/{number}/return")).json()
    assert (state["state"], state["last_attempt"], state["can_pay"]) == ("waiting", "failed", True)
    again = (await http.post(f"{API}/payments/{number}/retry")).json()
    assert again["redirect_url"] and not again["redirect_url"].endswith(pid)
    await decide(again["redirect_url"].rsplit("/", 1)[1])
    done = (await http.post(f"{API}/payments/{number}/return")).json()
    assert done["state"] == "paid"


@pytest.mark.parametrize(
    ("action", "inbox", "word"),
    [
        ("pay", 1, "paid"),
        ("no_callback", 0, "paid"),
        ("wrong_amount", 1, "paid"),
        ("fail", 1, "failed"),
        ("cancel", 1, "cancelled"),
    ],
)
async def test_every_button(
    customer_user: LoggedIn,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    action: str,
    inbox: int,
    word: str,
) -> None:
    switch_on(monkeypatch)
    placed = (await place(customer_user, db_session, "bkash")).json()
    path = placed["redirect_url"].removeprefix(get_settings().API_BASE_URL)
    back = await customer_user.client.post(path, data={"action": action})
    assert back.headers["location"].endswith(f"status={word}")
    assert await count(db_session, "SELECT count(*) FROM webhooks_inbox") == inbox


async def test_callbacks_are_only_hints(
    customer_user: LoggedIn, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    switch_on(monkeypatch)
    http = customer_user.client
    placed = (await place(customer_user, db_session, "bkash")).json()
    pid = placed["redirect_url"].rsplit("/", 1)[1]
    url = f"{API}/webhooks/payments/bkash"
    # an unknown payment is answered and not kept; no id or too large is refused
    assert (await http.post(url, json={"paymentID": "unknown"})).status_code == 200
    assert (await http.post(url, json={})).status_code == 400
    assert (await http.post(url, content=b"x" * 70_000)).status_code == 400
    assert await count(db_session, "SELECT count(*) FROM webhooks_inbox") == 0
    # a made up "paid" message: the company is asked and says pending
    assert (await http.post(url, json={"paymentID": pid, "status": "paid"})).status_code == 200
    inbox = await count(db_session, "SELECT id FROM webhooks_inbox")
    assert await build_webhooks_service(db_session).process(inbox) == "processed"
    assert await count(db_session, "SELECT payment_status FROM orders") == "unpaid"
    # a company that cannot be asked: the message is kept as failed
    from app.core.redis import get_redis

    await get_redis().delete(f"fakepay:{pid}")
    await http.post(url, json={"paymentID": pid, "n": 2})
    other = await count(db_session, "SELECT id FROM webhooks_inbox WHERE status = 'received'")
    assert await build_webhooks_service(db_session).process(other) == "failed"
    stored = await db_session.scalar(
        text("SELECT body FROM webhooks_inbox WHERE id = :id"), {"id": other}
    )
    assert json.loads(stored)["payment_id"] == pid


async def test_the_pretend_page_only_for_the_pretend_company(
    customer_user: LoggedIn, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    switch_on(monkeypatch)
    http = customer_user.client
    assert (await http.get(f"{API}/webhooks/fake-pay/none")).status_code == 404
    assert (
        await http.post(f"{API}/webhooks/fake-pay/none", data={"action": "pay"})
    ).status_code == 404
    monkeypatch.setattr(get_settings(), "ENV", "production")
    assert (await http.get(f"{API}/webhooks/fake-pay/none")).status_code == 404
    monkeypatch.setattr(get_settings(), "ENV", "development")
    monkeypatch.setattr(get_settings(), "PAYMENT_PROVIDER", "live")
    assert (await http.get(f"{API}/webhooks/fake-pay/none")).status_code == 404


async def test_another_persons_order_is_not_found(
    customer_user: LoggedIn,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    new_client: Any,
) -> None:
    from tests.factories import DEFAULT_PASSWORD, create_user

    switch_on(monkeypatch)
    placed = (await place(customer_user, db_session, "bkash")).json()
    stranger = await create_user(db_session)
    http = new_client()
    await http.post(
        f"{API}/auth/login", json={"identifier": stranger.phone, "password": DEFAULT_PASSWORD}
    )
    for action in ("return", "retry"):
        response = await http.post(f"{API}/payments/{placed['order_number']}/{action}")
        assert response.status_code == 404, response.text
