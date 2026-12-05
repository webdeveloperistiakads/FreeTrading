"""Endpoint tests for cart."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from conftest import LoggedIn
from tests.factories import create_shop

ID = str(uuid.uuid4())
CALLS: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "/api/v1/cart", None),
    ("POST", "/api/v1/cart/items", {"variant_id": ID, "qty": 1}),
    ("PATCH", f"/api/v1/cart/items/{ID}", {"qty": 2}),
    ("DELETE", f"/api/v1/cart/items/{ID}", None),
    ("DELETE", "/api/v1/cart", None),
]


async def test_add_change_remove(customer_user: LoggedIn, db_session: AsyncSession) -> None:
    shop = await create_shop(db_session)
    http = customer_user.client
    assert (await http.get("/api/v1/cart")).json()["item_count"] == 0
    r = await http.post("/api/v1/cart/items", json={"variant_id": str(shop.first.variant_id)})
    assert r.status_code == 200, r.text
    item = r.json()["groups"][0]["items"][0]["id"]
    r = await http.patch(f"/api/v1/cart/items/{item}", json={"qty": 3})
    assert r.json()["subtotal_poisha"] == 195_000
    assert (await http.delete(f"/api/v1/cart/items/{item}")).json()["item_count"] == 0
    assert (await http.delete("/api/v1/cart")).status_code == 200


@pytest.mark.parametrize(("method", "url", "body"), CALLS)
async def test_guests_get_login_required(
    db_client: httpx.AsyncClient, method: str, url: str, body: dict[str, Any] | None
) -> None:
    r = await db_client.request(method, url, json=body)
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "login_required"


@pytest.mark.parametrize(("method", "url", "body"), CALLS)
async def test_only_customers(
    seller_user: LoggedIn, method: str, url: str, body: dict[str, Any] | None
) -> None:
    r = await seller_user.client.request(method, url, json=body)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("POST", "/api/v1/cart/items", {"variant_id": ID, "qty": 11}),
        ("POST", "/api/v1/cart/items", {"qty": 1}),
        ("PATCH", f"/api/v1/cart/items/{ID}", {"qty": 0}),
        ("DELETE", "/api/v1/cart/items/not-a-uuid", None),
    ],
)
async def test_bad_input(
    customer_user: LoggedIn, method: str, url: str, body: dict[str, Any] | None
) -> None:
    r = await customer_user.client.request(method, url, json=body)
    assert r.status_code == 422
