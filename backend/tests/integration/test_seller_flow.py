"""The Phase 5 checks, through the real app and get_db (commit, then events).

A seller registers, uploads KYC, is approved (by the review service, standing in for the Phase 6
admin screens), adds a product, receives an order, confirms, packs, books the fake courier, and a
courier webhook delivers it and collects the cash. Redis, SMS, courier, PDF and storage are fakes.
Celery tasks are captured and then run with the worker's own code.
"""

import json
import uuid
from urllib.parse import urlsplit

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import events
from app.core.config import get_settings
from app.integrations.storage import get_storage
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.sellers.dependencies import build_seller_accounts
from app.workers.tasks import couriers as courier_tasks
from tests.factories import create_category, seed_geo
from tests.factories.seller import PICKUP
from tests.integration.test_checkout_flow import add_address, browser, place, sign_up

Maker = async_sessionmaker[AsyncSession]
Tasks = dict[str, list[tuple[object, ...]]]
SECRET = "hook-secret-for-tests"


@pytest.fixture
def worker(app_db: Maker, monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the Celery task code use the test database."""
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def session_for_tasks():  # type: ignore[no-untyped-def]
        async with app_db() as session:
            yield session
            await session.commit()

    monkeypatch.setattr(courier_tasks, "task_session", session_for_tasks)
    monkeypatch.setattr(get_settings(), "PATHAO_WEBHOOK_SECRET", SECRET)


async def run_in_session(maker: Maker, work):  # type: ignore[no-untyped-def]
    """Do something as a script would: commit, then run the events."""
    pending = events.start_collecting()
    async with maker() as session:
        result = await work(session)
        await session.commit()
    await events.flush(pending)
    return result


async def test_from_registration_to_collected_cash(
    app_db: Maker,
    worker: None,
    sms_outbox: list[tuple[str, str]],
    task_calls: Tasks,
    fake_pdf: list[str],
) -> None:
    async with app_db() as session:
        geo = await seed_geo(session)
        category = await create_category(session, "home-kitchen")
        from app.modules.shipping.dependencies import get_shipping_service

        await get_shipping_service(session).sync_default_zones()
        await session.commit()

    async with browser() as seller, browser() as buyer:
        # ---- register
        await sign_up(seller, sms_outbox, "01712000001")
        r = await seller.get("/api/v1/seller/shop")
        assert r.status_code == 403 and r.json()["error"]["code"] == "not_a_seller"
        r = await seller.post(
            "/api/v1/seller/register",
            json={"shop_name": "Nil Pottery", "phone": "01911222333"},
        )
        assert r.status_code == 201, r.text
        shop = r.json()
        assert shop["status"] == "pending_kyc" and shop["slug"] == "nil-pottery"
        r = await seller.patch(
            "/api/v1/seller/shop", json={k: v for k, v in PICKUP.items() if k != "phone"}
        )
        assert r.status_code == 200, r.text

        # ---- KYC: signed upload to private storage, save, submit
        keys = {}
        for field, kind, data in (
            ("nid_front_key", "image/jpeg", b"\xff\xd8\xff\xe0 front"),
            ("nid_back_key", "image/png", b"\x89PNG\r\n\x1a\n back"),
            ("trade_licence_key", "application/pdf", b"%PDF-1.4 licence"),
        ):
            r = await seller.post(
                "/api/v1/seller/kyc/upload-url",
                json={"content_type": kind, "size_bytes": len(data)},
            )
            assert r.status_code == 200, r.text
            key = r.json()["key"]
            assert key.startswith(f"private/kyc/{shop['id']}/")
            await get_storage().put(key, data, kind)  # what the browser PUTs to the link
            keys[field] = key
        r = await seller.put(
            "/api/v1/seller/kyc",
            json={"nid_number": "1234567890", "trade_licence_number": "TL-99", **keys},
        )
        assert r.status_code == 200, r.text
        r = await seller.post("/api/v1/seller/kyc/submit")
        assert r.json()["status"] == "in_review", r.text

        # ---- a product, which cannot be published before approval
        r = await seller.post(
            "/api/v1/seller/products",
            json={
                "name": "Clay water jug",
                "category_id": str(category),
                "variants": [{"price_poisha": 45_000, "stock": 5, "weight_grams": 900}],
            },
        )
        assert r.status_code == 201, r.text
        product = r.json()
        r = await seller.post(f"/api/v1/seller/products/{product['id']}/submit")
        assert r.status_code == 409 and r.json()["error"]["code"] == "shop_not_active"

        await run_in_session(
            app_db, lambda s: build_seller_accounts(s).review("nil-pottery", "active")
        )
        r = await seller.post(f"/api/v1/seller/products/{product['id']}/submit")
        assert r.json()["status"] == "pending_review", r.text
        await run_in_session(
            app_db,
            lambda s: build_catalog_service(s).set_status(uuid.UUID(product["id"]), "active"),
        )
        assert (await buyer.get(f"/api/v1/products/{product['slug']}")).status_code == 200

        # ---- a customer orders it; the shop is told
        await sign_up(buyer, sms_outbox, "01712000002")
        r = await buyer.post(
            "/api/v1/cart/items", json={"variant_id": product["variants"][0]["id"], "qty": 2}
        )
        assert r.status_code == 200, r.text
        address = await add_address(buyer, geo)
        sms_outbox.clear()
        placed = await place(buyer, address, 96_000)
        assert placed.status_code == 201, placed.text
        number = placed.json()["order_number"]
        parcel = f"{number}-A"
        assert any(p == "+8801911222333" and parcel in t for p, t in sms_outbox)
        notes = (await seller.get("/api/v1/seller/notifications")).json()
        assert notes[0]["template"] == "seller_new_order" and parcel in notes[0]["text"]
        listing = (await seller.get("/api/v1/seller/orders?status=pending")).json()
        assert [o["number"] for o in listing["items"]] == [parcel]

        # ---- confirm, pack, book
        r = await seller.post(f"/api/v1/seller/orders/{parcel}/confirm")
        assert r.status_code == 200 and r.json()["status"] == "confirmed", r.text
        r = await seller.post(f"/api/v1/seller/orders/{parcel}/pack")
        assert r.json()["actions"] == ["book_courier", "cancel"], r.text
        r = await seller.post(
            f"/api/v1/seller/orders/{parcel}/book-courier", json={"courier": "pathao"}
        )
        assert r.status_code == 202 and r.json()["status"] == "booking", r.text
        assert r.json()["weight_grams"] == 1800
        ((shipment_id,),) = task_calls["book"]
        assert await courier_tasks.run_booking(str(shipment_id)) == "booked"
        assert await courier_tasks.run_booking(str(shipment_id)) == "skipped"  # a repeat
        detail = (await seller.get(f"/api/v1/seller/orders/{parcel}")).json()
        shipment = detail["shipment"]
        assert shipment["status"] == "booked" and detail["status"] == "packed"
        r = await seller.get(f"/api/v1/seller/orders/{parcel}/label")
        assert r.status_code == 200, r.text
        assert urlsplit(r.json()["url"]).path.endswith(".pdf")
        assert shipment["tracking_code"] in fake_pdf[-1] and "Collect Tk 960" in fake_pdf[-1]

        # ---- webhooks: wrong secret refused, the right one processed once
        message = json.dumps(
            {"consignment_id": shipment["consignment_id"], "event": "order.delivered"}
        )
        url = "/api/v1/webhooks/pathao"
        r = await buyer.post(url, content=message, headers={"X-PATHAO-Signature": "wrong"})
        assert r.status_code == 401 and task_calls["webhooks"] == []
        async with browser() as courier:
            good = {"X-PATHAO-Signature": SECRET}
            sms_outbox.clear()
            r = await courier.post(url, content=message, headers=good)
            assert r.status_code == 200 and r.json() == {"ok": True}, r.text
            assert (await courier.post(url, content=message, headers=good)).status_code == 200
        ((inbox_id,),) = task_calls["webhooks"]  # the repeat queued nothing
        assert await courier_tasks.run_webhook(str(inbox_id)) == "processed"
        assert await courier_tasks.run_webhook(str(inbox_id)) == "skipped"

        order = (await buyer.get(f"/api/v1/orders/{number}")).json()
        assert order["status"] == "delivered"
        assert order["payment"]["status"] == "collected"
        assert order["payment"]["amount_poisha"] == 96_000
        part = order["seller_orders"][0]
        assert part["tracking_code"] == shipment["tracking_code"]
        assert [e["status"] for e in part["timeline"]] == [
            "pending",
            "confirmed",
            "packed",
            "handed_to_courier",
            "out_for_delivery",
            "delivered",
        ]
        texts = [t for p, t in sms_outbox if p == "+8801712345678"]
        assert len(texts) == 1 and "was delivered" in texts[0]  # skipped steps send nothing

    async with app_db() as session:
        count = lambda q: session.scalar(text(q))  # noqa: E731
        assert await count("SELECT count(*) FROM webhooks_inbox") == 1
        assert await count("SELECT count(*) FROM shipment_events") == 1
        actors = (
            await session.execute(
                text("SELECT actor_type FROM order_status_events ORDER BY created_at")
            )
        ).scalars()
        assert list(actors) == ["customer", "seller", "seller", "courier", "courier", "courier"]
        stock = (await session.execute(text("SELECT stock, reserved FROM product_variants"))).one()
        assert tuple(stock) == (3, 0)


async def test_a_seller_cannot_reach_another_shops_data(
    app_db: Maker, sms_outbox: list[tuple[str, str]]
) -> None:
    async with app_db() as session:
        geo = await seed_geo(session)
        category = await create_category(session, "home-kitchen")
        await session.commit()
    async with browser() as first, browser() as second, browser() as buyer:
        shops = {}
        for http, phone, name in ((first, "01712000003", "One"), (second, "01712000004", "Two")):
            await sign_up(http, sms_outbox, phone)
            r = await http.post(
                "/api/v1/seller/register",
                json={"shop_name": f"Shop {name}", "phone": phone},
            )
            assert r.status_code == 201, r.text
            made = await http.post(
                "/api/v1/seller/products",
                json={
                    "name": f"Item of {name}",
                    "category_id": str(category),
                    "variants": [{"price_poisha": 10_000, "stock": 5}],
                },
            )
            shops[name] = (r.json(), made.json())
        for _, (shop, _product) in shops.items():
            await run_in_session(
                app_db,
                lambda s, slug=shop["slug"]: _approve(s, slug),
            )
        for _, (_shop, product) in shops.items():
            await run_in_session(app_db, lambda s, p=product["id"]: _publish(s, p))

        await sign_up(buyer, sms_outbox, "01712000005")
        _, product_one = shops["One"]
        await buyer.post(
            "/api/v1/cart/items", json={"variant_id": product_one["variants"][0]["id"]}
        )
        placed = await place(buyer, await add_address(buyer, geo), 16_000)
        assert placed.status_code == 201, placed.text
        parcel = placed.json()["seller_order_numbers"][0]
        variant = product_one["variants"][0]["id"]
        base = f"/api/v1/seller/products/{product_one['id']}"

        # shop two tries every door of shop one, changing the ids
        attempts = [
            ("GET", f"/api/v1/seller/orders/{parcel}", None),
            ("POST", f"/api/v1/seller/orders/{parcel}/confirm", None),
            ("POST", f"/api/v1/seller/orders/{parcel}/pack", None),
            ("POST", f"/api/v1/seller/orders/{parcel}/cancel", {"reason": "not mine"}),
            ("POST", f"/api/v1/seller/orders/{parcel}/book-courier", {"courier": "pathao"}),
            ("GET", f"/api/v1/seller/orders/{parcel}/label", None),
            ("GET", base, None),
            ("PATCH", base, {"name": "Taken over"}),
            ("DELETE", base, None),
            ("POST", f"{base}/submit", None),
            ("POST", f"{base}/variants", {"price_poisha": 1}),
            ("PATCH", f"{base}/variants/{variant}", {"price_poisha": 1}),
            ("DELETE", f"{base}/variants/{variant}", None),
            ("POST", f"{base}/images", {"key": "uploads/x/abcdefgh.jpg"}),
            ("DELETE", f"{base}/images/{uuid.uuid4()}", None),
            ("PATCH", f"/api/v1/seller/inventory/{variant}", {"stock": 0}),
        ]
        for method, url, body in attempts:
            r = await second.request(method, url, json=body)
            assert r.status_code == 404, f"{method} {url}: {r.status_code} {r.text}"
        for url in ("/api/v1/seller/orders", "/api/v1/seller/products", "/api/v1/seller/inventory"):
            listed = (await second.get(url)).text
            assert parcel not in listed and "Item of One" not in listed
        stats = (await second.get("/api/v1/seller/stats")).json()
        assert stats["today"]["orders"] == 0
        # and nothing changed
        mine = (await first.get(f"/api/v1/seller/orders/{parcel}")).json()
        assert mine["status"] == "pending"
        assert (await first.get(base)).json()["name"] == "Item of One"


async def _approve(session: AsyncSession, slug: str) -> None:
    from sqlalchemy import update

    from app.modules.sellers.models import Seller

    await session.execute(
        update(Seller).where(Seller.slug == slug).values(status="active", is_active=True)
    )


async def _publish(session: AsyncSession, product_id: str) -> None:
    catalog = build_catalog_service(session)
    await catalog.set_status(uuid.UUID(product_id), "pending_review")
    await catalog.set_status(uuid.UUID(product_id), "active")
