"""Every /seller endpoint: success, not logged in (401), not allowed (403), bad input (422)."""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from conftest import LoggedIn
from tests.factories import create_category, create_user
from tests.factories.seller import make_world, place

ID = str(uuid.uuid4())
S = "/api/v1/seller"
ACCOUNT = {"type": "bkash", "account_name": "Nil", "account_number": "01712345678"}
PRODUCT = {"name": "A product", "category_id": ID, "variants": [{"price_poisha": 100}]}
Call = tuple[str, str, dict[str, Any] | None]
CALLS: list[Call] = [
    ("GET", f"{S}/shop", None),
    ("PATCH", f"{S}/shop", {"description": "x"}),
    ("GET", f"{S}/notifications", None),
    ("GET", f"{S}/kyc", None),
    ("POST", f"{S}/kyc/upload-url", {"content_type": "image/png", "size_bytes": 10}),
    ("PUT", f"{S}/kyc", {"tin": "1"}),
    ("POST", f"{S}/kyc/submit", None),
    ("GET", f"{S}/payout-accounts", None),
    ("POST", f"{S}/payout-accounts", ACCOUNT),
    ("PATCH", f"{S}/payout-accounts/{ID}", ACCOUNT),
    ("DELETE", f"{S}/payout-accounts/{ID}", None),
    ("GET", f"{S}/members", None),
    ("POST", f"{S}/members", {"phone": "01712345678"}),
    ("DELETE", f"{S}/members/{ID}", None),
    ("GET", f"{S}/products", None),
    ("POST", f"{S}/products", PRODUCT),
    ("GET", f"{S}/products/{ID}", None),
    ("PATCH", f"{S}/products/{ID}", {"cod": False}),
    ("DELETE", f"{S}/products/{ID}", None),
    ("POST", f"{S}/products/{ID}/submit", None),
    ("POST", f"{S}/products/{ID}/variants", {"price_poisha": 100}),
    ("PATCH", f"{S}/products/{ID}/variants/{ID}", {"price_poisha": 100}),
    ("DELETE", f"{S}/products/{ID}/variants/{ID}", None),
    ("POST", f"{S}/products/{ID}/images", {"key": "uploads/abc/def.jpg"}),
    ("DELETE", f"{S}/products/{ID}/images/{ID}", None),
    ("GET", f"{S}/inventory", None),
    ("PATCH", f"{S}/inventory/{ID}", {"stock": 1}),
    ("GET", f"{S}/stats", None),
    ("GET", f"{S}/orders", None),
    ("GET", f"{S}/orders/FT-1-A", None),
    ("POST", f"{S}/orders/FT-1-A/confirm", None),
    ("POST", f"{S}/orders/FT-1-A/pack", None),
    ("POST", f"{S}/orders/FT-1-A/cancel", {"reason": "no stock"}),
    ("POST", f"{S}/orders/FT-1-A/book-courier", {"courier": "redx"}),
    ("GET", f"{S}/orders/FT-1-A/label", None),
]
REGISTER: Call = ("POST", f"{S}/register", {"shop_name": "My shop", "phone": "01712345678"})


@pytest.mark.parametrize(("method", "url", "body"), [REGISTER, *CALLS])
async def test_guests(
    db_client: httpx.AsyncClient, method: str, url: str, body: dict[str, Any] | None
) -> None:
    assert (await db_client.request(method, url, json=body)).status_code == 401


@pytest.mark.parametrize(("method", "url", "body"), CALLS)
async def test_people_without_a_shop(
    customer_user: LoggedIn, method: str, url: str, body: dict[str, Any] | None
) -> None:
    r = await customer_user.client.request(method, url, json=body)
    assert r.status_code == 403 and r.json()["error"]["code"] == "not_a_seller", r.text


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("POST", f"{S}/register", {"shop_name": "x", "phone": "123"}),
        ("PATCH", f"{S}/shop", {"phone": "123"}),
        ("PATCH", f"{S}/shop", {"logo_key": "private/kyc/x.jpg"}),
        ("POST", f"{S}/kyc/upload-url", {"content_type": "text/html", "size_bytes": 10}),
        ("PUT", f"{S}/kyc", {"nid_number": "123456789"}),
        ("POST", f"{S}/payout-accounts", {**ACCOUNT, "type": "cash"}),
        ("PATCH", f"{S}/payout-accounts/{ID}", {**ACCOUNT, "routing_number": "12"}),
        ("DELETE", f"{S}/payout-accounts/nope", None),
        ("POST", f"{S}/members", {"phone": "abc"}),
        ("DELETE", f"{S}/members/nope", None),
        ("GET", f"{S}/products?status=live", None),
        ("POST", f"{S}/products", {**PRODUCT, "variants": []}),
        ("PATCH", f"{S}/products/{ID}", {"return_days": 99}),
        ("GET", f"{S}/products/nope", None),
        ("DELETE", f"{S}/products/nope", None),
        ("POST", f"{S}/products/nope/submit", None),
        ("POST", f"{S}/products/{ID}/variants", {"price_poisha": 0}),
        ("PATCH", f"{S}/products/{ID}/variants/{ID}", {"price_poisha": -1}),
        ("DELETE", f"{S}/products/{ID}/variants/nope", None),
        ("POST", f"{S}/products/{ID}/images", {"key": "short"}),
        ("DELETE", f"{S}/products/{ID}/images/nope", None),
        ("GET", f"{S}/inventory?limit=0", None),
        ("PATCH", f"{S}/inventory/{ID}", {"stock": -1}),
        ("PATCH", f"{S}/inventory/{ID}", {"stock": 1, "reason": "order_reserved"}),
        ("GET", f"{S}/orders?status=lost", None),
        ("GET", f"{S}/orders?limit=500", None),
        ("POST", f"{S}/orders/FT-1-A/cancel", {"reason": ""}),
        ("POST", f"{S}/orders/FT-1-A/book-courier", {"courier": "dhl"}),
    ],
)
async def test_bad_input(
    seller_user: LoggedIn,
    db_session: AsyncSession,
    method: str,
    url: str,
    body: dict[str, Any] | None,
) -> None:
    from tests.factories import create_shop_member

    if not url.endswith("/register"):
        await create_shop_member(db_session, seller_user.user.id)
    r = await seller_user.client.request(method, url, json=body)
    assert r.status_code == 422, f"{url}: {r.text}"


async def test_staff_are_limited(seller_user: LoggedIn, db_session: AsyncSession) -> None:
    from tests.factories import create_shop_member

    await create_shop_member(
        db_session, seller_user.user.id, role="staff", permissions={"orders": True}
    )
    http = seller_user.client
    assert (await http.get(f"{S}/orders")).status_code == 200
    stats = (await http.get(f"{S}/stats")).json()
    assert stats["today"]["sales_poisha"] is None  # no money permission
    for url, code in (
        (f"{S}/products", "permission_missing"),
        (f"{S}/inventory", "permission_missing"),
        (f"{S}/payout-accounts", "permission_missing"),
        (f"{S}/members", "owner_only"),
        (f"{S}/kyc", "owner_only"),
    ):
        r = await http.get(url)
        assert r.status_code == 403 and r.json()["error"]["code"] == code, url


async def test_shop_team_money_and_documents(
    seller_user: LoggedIn, db_session: AsyncSession
) -> None:
    http = seller_user.client
    r = await http.post(REGISTER[1], json=REGISTER[2])
    assert r.status_code == 201, r.text
    assert (await http.post(REGISTER[1], json=REGISTER[2])).status_code == 409
    assert (await http.get(f"{S}/shop")).json()["my_role"] == "owner"
    assert (await http.patch(f"{S}/shop", json={"description": "Clay"})).status_code == 200
    assert (await http.get(f"{S}/notifications")).json() == []
    link = await http.post(
        f"{S}/kyc/upload-url", json={"content_type": "image/png", "size_bytes": 12}
    )
    await get_storage().put(link.json()["key"], b"\x89PNG\r\n\x1a\nxx", "image/png")
    r = await http.put(f"{S}/kyc", json={"nid_front_key": link.json()["key"]})
    assert r.status_code == 200, r.text
    assert (await http.get(f"{S}/kyc")).json()["nid_front_key"]
    r = await http.post(f"{S}/kyc/submit")
    assert r.status_code == 409 and r.json()["error"]["code"] == "kyc_incomplete"

    made = await http.post(f"{S}/payout-accounts", json=ACCOUNT)
    assert made.status_code == 201, made.text
    account = made.json()["id"]
    assert (await http.get(f"{S}/payout-accounts")).json()[0]["id"] == account
    assert (await http.patch(f"{S}/payout-accounts/{account}", json=ACCOUNT)).status_code == 200
    assert (await http.delete(f"{S}/payout-accounts/{account}")).status_code == 204

    helper = await create_user(db_session)
    added = await http.post(f"{S}/members", json={"phone": helper.phone})
    assert added.status_code == 201, added.text
    assert len((await http.get(f"{S}/members")).json()) == 2
    assert (await http.delete(f"{S}/members/{added.json()['id']}")).status_code == 204


async def test_products_stock_and_orders(seller_user: LoggedIn, db_session: AsyncSession) -> None:
    world = await make_world(db_session, seller_user.user.id)
    http = seller_user.client
    category = await create_category(db_session, "toys")
    made = await http.post(f"{S}/products", json={**PRODUCT, "category_id": str(category)})
    assert made.status_code == 201, made.text
    product, variant = made.json()["id"], made.json()["variants"][0]["id"]
    base = f"{S}/products/{product}"
    assert (await http.get(f"{S}/products?status=draft")).json()["items"][0]["id"] == product
    assert (await http.get(base)).status_code == 200
    assert (await http.patch(base, json={"cod": False})).status_code == 200
    r = await http.post(f"{base}/variants", json={"name": "Blue", "price_poisha": 200})
    assert r.status_code == 201, r.text
    extra = r.json()["variants"][1]["id"]
    r = await http.patch(f"{base}/variants/{extra}", json={"price_poisha": 250})
    assert r.status_code == 200
    assert (await http.delete(f"{base}/variants/{extra}")).status_code == 200
    assert (await http.delete(f"{base}/variants/{variant}")).status_code == 409
    upload = await http.post(
        "/api/v1/uploads/image-url", json={"content_type": "image/jpeg", "size_bytes": 100}
    )
    await get_storage().put(upload.json()["key"], b"\xff\xd8\xff", "image/jpeg")
    r = await http.post(f"{base}/images", json={"key": upload.json()["key"]})
    assert r.status_code == 202, r.text
    assert (await http.delete(f"{base}/images/{ID}")).status_code == 404
    assert (await http.post(f"{base}/submit")).status_code == 200
    assert (await http.delete(base)).status_code == 204

    r = await http.patch(f"{S}/inventory/{world.mine.variant_id}", json={"stock": 3})
    assert r.status_code == 200 and r.json()["low"] is True, r.text
    assert (await http.get(f"{S}/inventory")).json()["items"][0]["stock"] == 3

    mine, _ = await place(db_session, world)
    assert (await http.get(f"{S}/stats")).json()["pending_to_confirm"] == 1
    assert (await http.get(f"{S}/orders")).json()["items"][0]["number"] == mine
    assert (await http.get(f"{S}/orders/{mine}")).json()["actions"] == ["confirm", "cancel"]
    assert (await http.post(f"{S}/orders/{mine}/confirm")).status_code == 200
    assert (await http.post(f"{S}/orders/{mine}/confirm")).status_code == 409
    r = await http.post(f"{S}/orders/{mine}/book-courier", json={"courier": "redx"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_ready_to_book"
    assert (await http.post(f"{S}/orders/{mine}/pack")).status_code == 200
    r = await http.post(f"{S}/orders/{mine}/book-courier", json={"courier": "manual"})
    assert r.status_code == 202 and r.json()["status"] == "booked", r.text
    assert (await http.get(f"{S}/orders/{mine}/label")).status_code == 200
    r = await http.post(f"{S}/orders/{mine}/cancel", json={"reason": "damaged item"})
    assert r.status_code == 200 and r.json()["status"] == "cancelled", r.text
    assert (await http.get(f"{S}/orders/{mine}/label")).status_code == 409


async def test_dev_upload_limit_is_larger_for_documents(db_client: httpx.AsyncClient) -> None:
    from urllib.parse import urlsplit

    from app.core.storage_urls import sign_local_upload

    six_mb = b"%PDF-" + b"0" * (6 * 1024 * 1024)
    for key, expected in (("private/kyc/s/a.pdf", 204), ("uploads/u/a.pdf", 400)):
        parts = urlsplit(sign_local_upload(key, "application/pdf", 60))
        r = await db_client.put(f"{parts.path}?{parts.query}", content=six_mb)
        assert r.status_code == expected, f"{key}: {r.status_code}"
