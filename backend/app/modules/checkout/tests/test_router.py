"""Endpoint tests for checkout."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from conftest import LoggedIn
from tests.factories.checkout import fill, idempotency, make_buyer

ID = str(uuid.uuid4())
QUOTE = {"address_id": ID}
PLACE = {"address_id": ID, "expected_total_poisha": 1000}
CALLS: list[tuple[str, dict[str, Any]]] = [
    ("/api/v1/checkout/quote", QUOTE),
    ("/api/v1/checkout/place", PLACE),
]


async def test_quote_and_place(customer_user: LoggedIn, db_session: AsyncSession) -> None:
    buyer = await make_buyer(db_session, customer_user.user.id)
    await fill(db_session, buyer)
    http = customer_user.client
    address = {"address_id": str(buyer.address_id)}
    r = await http.post("/api/v1/checkout/quote", json=address)
    assert r.status_code == 200, r.text
    total = r.json()["total_poisha"]
    r = await http.post(
        "/api/v1/checkout/place",
        json={**address, "expected_total_poisha": total, "note": "Call first"},
        headers=idempotency(),
    )
    assert r.status_code == 201, r.text
    assert r.json()["total_display"] == "Tk 1,250"


async def test_the_same_key_with_other_data_is_refused(
    customer_user: LoggedIn, db_session: AsyncSession
) -> None:
    buyer = await make_buyer(db_session, customer_user.user.id)
    await fill(db_session, buyer)
    body = {"address_id": str(buyer.address_id), "expected_total_poisha": 125_000}
    headers = idempotency()
    http = customer_user.client
    assert (
        await http.post("/api/v1/checkout/place", json=body, headers=headers)
    ).status_code == 201
    r = await http.post("/api/v1/checkout/place", json={**body, "note": "other"}, headers=headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "idempotency_key_reused"


@pytest.mark.parametrize(("url", "body"), CALLS)
async def test_guests_get_login_required(
    db_client: httpx.AsyncClient, url: str, body: dict[str, Any]
) -> None:
    r = await db_client.post(url, json=body, headers=idempotency())
    assert r.status_code == 401 and r.json()["error"]["code"] == "login_required"


@pytest.mark.parametrize(("url", "body"), CALLS)
async def test_only_customers(seller_user: LoggedIn, url: str, body: dict[str, Any]) -> None:
    r = await seller_user.client.post(url, json=body, headers=idempotency())
    assert r.status_code == 403


@pytest.mark.parametrize(
    ("url", "body", "headers"),
    [
        ("/api/v1/checkout/quote", {}, {}),
        (
            "/api/v1/checkout/quote",
            {"address_id": ID, "address": {"delivery_zone": "inside_dhaka"}},
            {},
        ),
        ("/api/v1/checkout/quote", {"address": {"area": "Uttara"}}, {}),
        ("/api/v1/checkout/place", {"address_id": ID}, {"Idempotency-Key": "abcdefgh1234"}),
        ("/api/v1/checkout/place", PLACE, {}),  # the key is required
        ("/api/v1/checkout/place", PLACE, {"Idempotency-Key": "short"}),
    ],
)
async def test_bad_input(
    customer_user: LoggedIn, url: str, body: dict[str, Any], headers: dict[str, str]
) -> None:
    r = await customer_user.client.post(url, json=body, headers=headers)
    assert r.status_code == 422, r.text
