"""The Phase 4 gate: a real customer orders with cash on delivery.

Runs through the real app and the real get_db (commit, then events). Redis, SMS, PDF and storage
are the fakes.
"""

import asyncio
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.integrations.storage import get_storage
from app.main import create_app
from app.modules.invoices.models import Invoice
from app.modules.orders.dependencies import build_orders_service
from app.modules.orders.models import Order
from tests.factories import (
    DEFAULT_PASSWORD,
    Geo,
    Shop,
    address_payload,
    create_shop,
    last_code,
    seed_geo,
    stock_of,
)

Maker = async_sessionmaker[AsyncSession]


@asynccontextmanager
async def browser() -> AsyncIterator[httpx.AsyncClient]:
    """A client with its own cookies that sends the CSRF header like the website."""
    app = create_app()
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:

        async def csrf(request: httpx.Request) -> None:
            token = http.cookies.get("freya_csrf")
            if token and request.method not in ("GET", "HEAD", "OPTIONS"):
                request.headers["X-CSRF-Token"] = token

        http.event_hooks["request"].append(csrf)
        yield http


async def sign_up(http: httpx.AsyncClient, outbox: list[tuple[str, str]], phone: str) -> None:
    e164 = f"+88{phone}"
    r = await http.post("/api/v1/auth/otp/request", json={"phone": phone, "purpose": "signup"})
    assert r.status_code == 200, r.text
    r = await http.post(
        "/api/v1/auth/otp/verify",
        json={"phone": phone, "code": last_code(outbox, e164), "purpose": "signup"},
    )
    assert r.status_code == 200, r.text
    r = await http.post(
        "/api/v1/auth/signup",
        json={
            "name": "Rafiq Hasan",
            "phone": phone,
            "password": DEFAULT_PASSWORD,
            "accepted_terms": True,
            "signup_token": r.json()["signup_token"],
        },
    )
    assert r.status_code in (200, 201), r.text


@pytest.fixture
async def world(app_db: Maker) -> tuple[Shop, Geo]:
    async with app_db() as session:
        geo = await seed_geo(session)
        shop = await create_shop(session)
        await session.commit()
    return shop, geo


async def add_address(http: httpx.AsyncClient, geo: Geo) -> str:
    r = await http.post("/api/v1/me/addresses", json=address_payload(geo))
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def fill_cart(http: httpx.AsyncClient, *variant_ids: uuid.UUID, qty: int = 1) -> None:
    for variant_id in variant_ids:
        r = await http.post("/api/v1/cart/items", json={"variant_id": str(variant_id), "qty": qty})
        assert r.status_code == 200, r.text


async def place(
    http: httpx.AsyncClient, address_id: str, total: int, key: str | None = None
) -> httpx.Response:
    return await http.post(
        "/api/v1/checkout/place",
        json={"address_id": address_id, "expected_total_poisha": total},
        headers={"Idempotency-Key": key or uuid.uuid4().hex},
    )


async def count(maker: Maker, model: type[Order] | type[Invoice]) -> int:
    async with maker() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def test_the_first_real_order(
    app_db: Maker,
    world: tuple[Shop, Geo],
    sms_outbox: list[tuple[str, str]],
    task_calls: dict[str, list[tuple[object, ...]]],
    fake_pdf: list[str],
) -> None:
    shop, geo = world
    async with browser() as http:
        await sign_up(http, sms_outbox, "01711000001")
        await fill_cart(http, shop.first.variant_id, qty=2)
        await fill_cart(http, shop.second.variant_id)
        address_id = await add_address(http, geo)

        cart = (await http.get("/api/v1/cart")).json()
        assert len(cart["groups"]) == 2
        assert cart["subtotal_poisha"] == 184_000

        r = await http.post("/api/v1/checkout/quote", json={"address_id": address_id})
        assert r.status_code == 200, r.text
        quote = r.json()
        assert quote["delivery_zone"] == "inside_dhaka"
        assert quote["delivery_fee_poisha"] == 6000
        assert quote["total_poisha"] == 190_000
        assert quote["problems"] == []

        placed = await place(http, address_id, quote["total_poisha"])
        assert placed.status_code == 201, placed.text
        number = placed.json()["order_number"]
        assert re.fullmatch(r"FT-\d{6}-\d{4}", number)
        assert placed.json()["seller_order_numbers"] == [f"{number}-A", f"{number}-B"]

        # two seller orders, stock held, cart empty
        order = (await http.get(f"/api/v1/orders/{number}")).json()
        assert [p["status"] for p in order["seller_orders"]] == ["pending", "pending"]
        assert order["payment"] == {
            "method": "cod",
            "status": "pending",
            "amount_poisha": 190_000,
            "amount_display": "Tk 1,900",
            "collected_at": None,
            "reference": None,
            "paid_at": None,
        }
        assert re.fullmatch(r"FT-INV-\d{4}-\d{6}", order["invoice_number"])
        assert (await http.get("/api/v1/cart")).json()["item_count"] == 0
        async with app_db() as session:
            assert await stock_of(session, shop.first.variant_id) == (10, 2)
            assert await stock_of(session, shop.second.variant_id) == (10, 1)

        # the SMS the fake provider would send
        assert (
            "+8801712345678",
            f"Freya Trading: order {number} placed. Total Tk 1,900, cash on delivery. "
            f"Track: {get_settings().site_link('/track')}",
        ) in sms_outbox

        # the invoice PDF: queued after the commit, built by the worker's code, kept private
        ((order_id,),) = task_calls["invoices"]
        async with app_db() as session:
            key = await build_orders_service(session).build_invoice(uuid.UUID(str(order_id)))
            await session.commit()
        assert key.startswith("private/invoices/FT-INV-")
        assert (await get_storage().get(key) or b"").startswith(b"%PDF")
        assert number in fake_pdf[0] and "Rafiq Hasan" in fake_pdf[0]
        link = await http.get(f"/api/v1/orders/{number}/invoice")
        assert link.status_code == 200, link.text
        assert key in link.json()["url"] and link.json()["expires_in_seconds"] == 300

        # cancel one parcel: its stock comes back and the rider collects less
        r = await http.post(
            f"/api/v1/orders/{number}/cancel",
            json={"reason": "Ordered by mistake", "seller_order_number": f"{number}-A"},
        )
        assert r.status_code == 200, r.text
        order = r.json()
        assert [p["status"] for p in order["seller_orders"]] == ["cancelled", "pending"]
        assert order["status"] == "pending"
        assert order["total_poisha"] == 60_000  # Tk 540 + Tk 60 delivery
        assert order["payment"]["amount_poisha"] == 60_000
        async with app_db() as session:
            assert await stock_of(session, shop.first.variant_id) == (10, 0)
            assert await stock_of(session, shop.second.variant_id) == (10, 1)
        assert len(task_calls["invoices"]) == 2  # rebuilt with the new amount

        # public tracking: no name, no address
        r = await http.post("/api/v1/track", json={"order_number": number, "phone": "01712345678"})
        assert r.status_code == 200, r.text
        assert "Rafiq" not in r.text and "Road 7" not in r.text
        assert [s["status"] for s in r.json()["shipments"]] == ["cancelled", "pending"]


async def test_same_idempotency_key_gives_one_order(
    app_db: Maker, world: tuple[Shop, Geo], sms_outbox: list[tuple[str, str]]
) -> None:
    shop, geo = world
    async with browser() as http:
        await sign_up(http, sms_outbox, "01711000002")
        await fill_cart(http, shop.first.variant_id)
        address_id = await add_address(http, geo)
        key = uuid.uuid4().hex
        first = await place(http, address_id, 71_000, key)
        again = await place(http, address_id, 71_000, key)
        assert first.status_code == 201, first.text
        assert again.status_code == 201
        assert again.json() == first.json()
    assert await count(app_db, Order) == 1
    assert await count(app_db, Invoice) == 1
    assert len([1 for _, text in sms_outbox if "placed" in text]) == 1


async def test_double_click_at_the_same_moment_gives_one_order(
    app_db: Maker, world: tuple[Shop, Geo], sms_outbox: list[tuple[str, str]]
) -> None:
    shop, geo = world
    async with browser() as http:
        await sign_up(http, sms_outbox, "01711000003")
        await fill_cart(http, shop.first.variant_id)
        address_id = await add_address(http, geo)
        key = uuid.uuid4().hex
        answers = await asyncio.gather(
            place(http, address_id, 71_000, key), place(http, address_id, 71_000, key)
        )
        assert [a.status_code for a in answers] == [201, 201], [a.text for a in answers]
        assert answers[0].json() == answers[1].json()
    assert await count(app_db, Order) == 1
    async with app_db() as session:
        assert await stock_of(session, shop.first.variant_id) == (10, 1)


@pytest.mark.parametrize("attempt", range(3))
async def test_two_buyers_one_last_item(
    app_db: Maker, sms_outbox: list[tuple[str, str]], attempt: int
) -> None:
    async with app_db() as session:
        geo = await seed_geo(session)
        shop = await create_shop(session, stock=1)
        await session.commit()

    async with browser() as one, browser() as two:
        buyers: list[tuple[httpx.AsyncClient, str]] = []
        for http, phone in ((one, "01711000004"), (two, "01711000005")):
            await sign_up(http, sms_outbox, phone)
            await fill_cart(http, shop.first.variant_id)
            buyers.append((http, await add_address(http, geo)))
        answers = await asyncio.gather(*(place(http, a, 71_000) for http, a in buyers))

    assert sorted(a.status_code for a in answers) == [201, 409], [a.text for a in answers]
    loser = next(a for a in answers if a.status_code == 409)
    assert loser.json()["error"]["code"] == "out_of_stock"
    assert await count(app_db, Order) == 1
    async with app_db() as session:
        assert await stock_of(session, shop.first.variant_id) == (1, 1)


async def test_a_failed_order_leaves_nothing_behind(
    app_db: Maker,
    world: tuple[Shop, Geo],
    sms_outbox: list[tuple[str, str]],
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    shop, geo = world
    async with browser() as http:
        await sign_up(http, sms_outbox, "01711000006")
        await fill_cart(http, shop.first.variant_id)
        address_id = await add_address(http, geo)
        key = uuid.uuid4().hex
        wrong = await place(http, address_id, 1, key)
        assert wrong.status_code == 409
        assert wrong.json()["error"]["code"] == "total_changed"
        assert wrong.json()["error"]["details"]["quote"]["total_poisha"] == 71_000
        assert await count(app_db, Order) == 0
        assert task_calls["invoices"] == []
        assert (await http.get("/api/v1/cart")).json()["item_count"] == 1
        # nothing was stored, so the same key works for the corrected attempt
        assert (await place(http, address_id, 71_000, key)).status_code == 201
