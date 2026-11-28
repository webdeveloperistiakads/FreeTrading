"""API tests for returns: the customer's and the shop's endpoints (admin: test_admin_endpoints).

Phase: 7
"""

import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.integrations.storage import get_storage
from conftest import LoggedIn
from tests.factories import DEFAULT_PASSWORD, create_user
from tests.factories.checkout import idempotency
from tests.factories.phase7 import phone_of, picture, received_parcel
from tests.factories.seller import make_world

V = "/api/v1"
MINE = [
    ("POST", "/returns/upload-url"),
    ("GET", "/returns/returnable"),
    ("POST", "/returns"),
    ("GET", "/returns"),
    ("GET", "/returns/FT-R-000001"),
]
SHOP = [
    ("GET", "/seller/returns"),
    ("GET", "/seller/returns/FT-R-000001"),
    ("POST", "/seller/returns/FT-R-000001/approve"),
    ("POST", "/seller/returns/FT-R-000001/reject"),
    ("POST", "/seller/returns/FT-R-000001/book-pickup"),
    ("POST", "/seller/returns/FT-R-000001/received"),
]


@pytest.mark.parametrize(("method", "path"), MINE + SHOP)
async def test_guests(db_client: httpx.AsyncClient, method: str, path: str) -> None:
    r = await db_client.request(method, V + path, json={}, headers=idempotency())
    assert r.status_code == 401, r.text


async def test_customers_are_not_shops(customer_user: LoggedIn) -> None:
    for method, path in SHOP:
        r = await customer_user.client.request(method, V + path, json={"reason": "Used"})
        assert r.status_code == 403, f"{method} {path}: {r.text}"


async def test_bad_input(customer_user: LoggedIn) -> None:
    http = customer_user.client
    for body in (
        {},
        {"seller_order_number": "FT-1-A", "items": [], "reason": "damaged"},
        {
            "seller_order_number": "FT-1-A",
            "items": [{"order_item_id": str(uuid.uuid4()), "qty": 0}],
            "reason": "damaged",
        },
        {
            "seller_order_number": "FT-1-A",
            "items": [{"order_item_id": str(uuid.uuid4()), "qty": 1}],
            "reason": "bored",
        },
    ):
        r = await http.post(f"{V}/returns", json=body, headers=idempotency())
        assert r.status_code == 422, r.text
    photo = {"content_type": "application/pdf", "size_bytes": 5}
    assert (await http.post(f"{V}/returns/upload-url", json=photo)).status_code == 422
    assert (await http.get(f"{V}/returns?limit=0")).status_code == 422
    assert (await http.get(f"{V}/returns/FT-R-999999")).status_code == 404


async def sign_in(new_client: Callable[[], httpx.AsyncClient], phone: str) -> httpx.AsyncClient:
    http = new_client()
    r = await http.post(f"{V}/auth/login", json={"identifier": phone, "password": DEFAULT_PASSWORD})
    assert r.status_code == 200, r.text
    return http


async def test_a_return_over_http(
    new_client: Callable[[], httpx.AsyncClient], db_session: AsyncSession
) -> None:
    owner = await create_user(db_session, roles=(Role.SELLER_OWNER,))
    owner_phone = str(owner.phone)
    world = await make_world(db_session, owner_id=owner.id)
    number, item = await received_parcel(db_session, world)
    customer = await sign_in(new_client, await phone_of(db_session, world.buyer.user_id))
    shop = await sign_in(new_client, owner_phone)
    (row,) = (await customer.get(f"{V}/returns/returnable")).json()
    assert row["order_item_id"] == str(item)
    link = await customer.post(
        f"{V}/returns/upload-url", json={"content_type": "image/jpeg", "size_bytes": 900}
    )
    assert link.status_code == 200, link.text
    await get_storage().put(link.json()["key"], picture(), "image/jpeg")
    body = {
        "seller_order_number": number,
        "items": [{"order_item_id": str(item), "qty": 1}],
        "reason": "damaged",
        "description": "Dented",
        "photo_keys": [link.json()["key"]],
    }
    assert (await customer.post(f"{V}/returns", json=body)).status_code == 422  # no key
    made = await customer.post(f"{V}/returns", json=body, headers=idempotency())
    assert made.status_code == 201, made.text
    code = made.json()["number"]
    assert (await customer.get(f"{V}/returns")).json()["items"][0]["number"] == code
    assert (await customer.get(f"{V}/returns/{code}")).json()["photo_urls"]
    assert (await shop.get(f"{V}/seller/returns?status=requested")).json()["items"]
    assert (await shop.get(f"{V}/seller/returns/{code}")).json()["can_approve"]
    bad = await shop.post(f"{V}/seller/returns/{code}/reject", json={})
    assert bad.status_code == 422
    early = await shop.post(f"{V}/seller/returns/{code}/book-pickup")
    assert early.status_code == 409
    approved = await shop.post(f"{V}/seller/returns/{code}/approve")
    assert approved.status_code == 200, approved.text
    received = await shop.post(f"{V}/seller/returns/{code}/received")
    assert received.json()["refund_total_poisha"] == 100_000
    again = await shop.post(f"{V}/seller/returns/{code}/reject", json={"reason": "Late"})
    assert again.status_code == 409
    other = await create_user(db_session, roles=(Role.CUSTOMER,))
    stranger = await sign_in(new_client, str(other.phone))
    assert (await stranger.get(f"{V}/returns/{code}")).status_code == 404
