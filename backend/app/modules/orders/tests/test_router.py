"""Endpoint tests for orders, tracking and the admin status move."""

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from conftest import LoggedIn
from tests.factories.checkout import fill, make_buyer, order

NUMBER = "FT-261126-0001"
CALLS: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "/api/v1/orders", None),
    ("GET", f"/api/v1/orders/{NUMBER}", None),
    ("POST", f"/api/v1/orders/{NUMBER}/cancel", {"reason": "no longer needed"}),
    ("GET", f"/api/v1/orders/{NUMBER}/invoice", None),
]
MOVE = f"/api/v1/admin/seller-orders/{NUMBER}-A/status"


async def mine(session: AsyncSession, user: LoggedIn) -> str:
    buyer = await make_buyer(session, user.user.id)
    await fill(session, buyer)
    return (await order(session, buyer)).order_number


async def test_list_detail_cancel_invoice(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    number = await mine(db_session, customer_user)
    http = customer_user.client
    listing = (await http.get("/api/v1/orders")).json()
    assert [o["number"] for o in listing["items"]] == [number]
    assert (await http.get(f"/api/v1/orders/{number}")).json()["total_display"] == "Tk 1,250"
    assert (await http.get(f"/api/v1/orders/{number}/invoice")).status_code == 200
    r = await http.post(f"/api/v1/orders/{number}/cancel", json={"reason": "not needed"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    r = await http.post(f"/api/v1/orders/{number}/cancel", json={"reason": "not needed"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_cancellable"


async def test_unknown_order_is_404(customer_user: LoggedIn) -> None:
    r = await customer_user.client.get(f"/api/v1/orders/{NUMBER}")
    assert r.status_code == 404 and r.json()["error"]["code"] == "order_not_found"


@pytest.mark.parametrize(("method", "url", "body"), CALLS)
async def test_guests(
    db_client: httpx.AsyncClient, method: str, url: str, body: dict[str, Any] | None
) -> None:
    assert (await db_client.request(method, url, json=body)).status_code == 401


@pytest.mark.parametrize(("method", "url", "body"), CALLS)
async def test_only_customers(
    seller_user: LoggedIn, method: str, url: str, body: dict[str, Any] | None
) -> None:
    assert (await seller_user.client.request(method, url, json=body)).status_code == 403


async def test_bad_input(customer_user: LoggedIn) -> None:
    http = customer_user.client
    assert (await http.get("/api/v1/orders?limit=0")).status_code == 422
    r = await http.post(f"/api/v1/orders/{NUMBER}/cancel", json={"reason": ""})
    assert r.status_code == 422
    assert (await http.get("/api/v1/orders?cursor=nonsense")).status_code == 400


async def test_track_is_public_limited_and_private(
    new_client: Callable[[], httpx.AsyncClient],
    customer_user: LoggedIn,
    db_session: AsyncSession,
) -> None:
    number = await mine(db_session, customer_user)
    guest = new_client()
    good = {"order_number": number, "phone": "01712345678"}
    r = await guest.post("/api/v1/track", json=good)
    assert r.status_code == 200, r.text
    assert set(r.json()) == {
        "order_number",
        "status",
        "status_label",
        "estimated_delivery",
        "delivery_zone",
        "shipments",
    }
    wrong_phone = await guest.post("/api/v1/track", json={**good, "phone": "01799999999"})
    wrong_number = await guest.post(
        "/api/v1/track", json={**good, "order_number": "FT-000000-0000"}
    )
    assert wrong_phone.status_code == wrong_number.status_code == 404
    first, second = wrong_phone.json()["error"], wrong_number.json()["error"]
    assert (first["code"], first["message"]) == (second["code"], second["message"])
    assert (await guest.post("/api/v1/track", json={"order_number": number})).status_code == 422
    for _ in range(6):  # 4 tries above counted 3 (the 422 does not), 10 are allowed
        await guest.post("/api/v1/track", json=good)
    await guest.post("/api/v1/track", json=good)
    limited = await guest.post("/api/v1/track", json=good)
    assert limited.status_code == 429 and "Retry-After" in limited.headers


async def test_admin_moves_a_parcel(admin_user: LoggedIn, db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session)
    await fill(db_session, buyer)
    number = (await order(db_session, buyer)).order_number
    url = f"/api/v1/admin/seller-orders/{number}-A/status"
    r = await admin_user.client.post(url, json={"status": "confirmed"})
    assert r.status_code == 422  # an admin always says why
    r = await admin_user.client.post(url, json={"status": "confirmed", "note": "Shop phoned"})
    assert r.status_code == 200, r.text
    assert r.json()["seller_orders"][0]["status"] == "confirmed"
    r = await admin_user.client.post(url, json={"status": "delivered", "note": "Skip ahead"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "invalid_status_move"
    assert (await admin_user.client.post(url, json={"status": "lost"})).status_code == 422


async def test_only_admins_move_parcels(
    db_client: httpx.AsyncClient, customer_user: LoggedIn
) -> None:
    body = {"status": "confirmed"}
    assert (await db_client.post(MOVE, json=body)).status_code == 404
    assert (await customer_user.client.post(MOVE, json=body)).status_code == 404
