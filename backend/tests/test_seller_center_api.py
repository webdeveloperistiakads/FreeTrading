"""What the Seller Center screens needed from the API (found with a real seller, d. 2 December):
search and status groups for orders, a customer total and line count, a hidden phone, seven days
of sales, a tracking link, category and code in the product list, saved pictures in a new order,
the next payout date, money on its way, and the customer on a return.

Phase: seller center, real API check
"""

import uuid
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.payout_schedule import next_payout_date
from app.integrations.couriers.tracking import tracking_url
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.catalog.exceptions import ImageOrderMismatch
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.orders.dependencies import build_orders_service
from app.modules.returns.dependencies import build_return_requests
from app.modules.sellers.exceptions import PermissionMissing
from tests.factories.checkout import advance
from tests.factories.money import TO_DOOR, delivered, placed, priced
from tests.factories.seller import ShopWorld, make_world, set_shop, staff_context


async def world_with_price(session: AsyncSession, price: int = 100_000) -> ShopWorld:
    world = await make_world(session)
    await priced(session, world, price)
    return world


# ---------------------------------------------------------------------- orders
async def test_orders_are_searched_by_number_and_customer_name(db_session: AsyncSession) -> None:
    world = await world_with_price(db_session)
    first = await placed(db_session, world)
    second = await placed(db_session, world)
    service = build_orders_service(db_session)
    everything = await service.seller_list(world.context, None, None, 20)
    assert {o.number for o in everything.items} == {first, second}
    # the name on the address (the factory's buyer is Rafiq Hasan)
    found = await service.seller_list(world.context, None, None, 20, "rafiq")
    assert {o.number for o in found.items} == {first, second}
    assert [
        o.number
        for o in (await service.seller_list(world.context, None, None, 20, second[-6:])).items
    ] == [second]
    assert (await service.seller_list(world.context, None, None, 20, "nobody")).items == []
    # a typed % or _ means itself: it must not match everything
    assert (await service.seller_list(world.context, None, None, 20, "%")).items == []
    assert (await service.seller_list(world.context, None, None, 20, "_")).items == []


async def test_orders_come_in_status_groups(db_session: AsyncSession) -> None:
    world = await world_with_price(db_session)
    new = await placed(db_session, world)
    packed = await placed(db_session, world)
    await advance(db_session, packed, "confirmed", "packed")
    confirmed = await placed(db_session, world)
    await advance(db_session, confirmed, "confirmed")
    service = build_orders_service(db_session)
    group = await service.seller_list(world.context, ["confirmed", "packed"], None, 20)
    assert {o.number for o in group.items} == {packed, confirmed}
    one = await service.seller_list(world.context, ["pending"], None, 20)
    assert [o.number for o in one.items] == [new]
    both = await service.seller_list(world.context, ["pending", "packed"], None, 20, "rafiq")
    assert {o.number for o in both.items} == {new, packed}


async def test_a_list_row_has_the_customers_total_and_the_number_of_lines(
    db_session: AsyncSession,
) -> None:
    world = await world_with_price(db_session, 100_000)
    await placed(db_session, world, qty=3)
    (row,) = (
        await build_orders_service(db_session).seller_list(world.context, None, None, 20)
    ).items
    assert row.item_count == 3 and row.item_lines == 1
    # goods Tk 3,000 + delivery inside Dhaka (Tk 60): what the customer pays, cash or not
    assert row.total_poisha == 306_000 and row.total_display == "Tk 3,060"
    assert row.cod_amount_poisha == 306_000


async def test_the_whole_phone_number_shows_only_for_the_courier_handover(
    db_session: AsyncSession,
) -> None:
    world = await world_with_price(db_session)
    number = await placed(db_session, world)
    service = build_orders_service(db_session)
    whole = (await service.seller_get(world.context, number)).address.phone
    assert "•" in whole and whole.startswith("+88017") and whole.endswith("678")
    await advance(db_session, number, "confirmed")
    assert "•" in (await service.seller_get(world.context, number)).address.phone
    await advance(db_session, number, "packed")
    assert (await service.seller_get(world.context, number)).address.phone == "+8801712345678"
    await advance(db_session, number, "handed_to_courier")
    assert "•" in (await service.seller_get(world.context, number)).address.phone


async def test_the_shop_sees_seven_days_of_sales_without_reading_each_order(
    db_session: AsyncSession,
) -> None:
    world = await world_with_price(db_session, 100_000)
    await placed(db_session, world, qty=2)
    cancelled = await placed(db_session, world)
    await advance(db_session, cancelled, "cancelled")
    old = await placed(db_session, world)
    await db_session.execute(
        text(
            "UPDATE orders SET placed_at = now() - interval '3 days' "
            "WHERE id = (SELECT order_id FROM seller_orders WHERE number = :n)"
        ),
        {"n": old},
    )
    db_session.expire_all()
    stats = await build_orders_service(db_session).seller_stats(world.context)
    week = stats.last_7_days
    assert len(week) == 7 and week[0].day < week[-1].day
    assert (week[-1].orders, week[-1].sales_poisha) == (
        1,
        200_000,
    )  # today: the cancelled one is left out
    assert sum(d.orders for d in week) == 2
    assert sum(d.sales_poisha or 0 for d in week) == 300_000
    assert week[-1].sales_display == "Tk 2,000"


async def test_staff_without_the_money_permission_get_the_days_without_sums(
    db_session: AsyncSession,
) -> None:
    world = await world_with_price(db_session)
    await placed(db_session, world)
    stats = await build_orders_service(db_session).seller_stats(
        staff_context(world.context, orders=True)
    )
    assert len(stats.last_7_days) == 7
    assert all(d.sales_poisha is None and d.sales_display is None for d in stats.last_7_days)
    assert stats.last_7_days[-1].orders == 1


# ---------------------------------------------------------------------- tracking link
def test_a_tracking_link_only_where_the_courier_page_needs_nothing_but_the_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "COURIERS_MODE", "live")
    assert tracking_url("steadfast", "SF 1/2") == "https://steadfast.com.bd/t/SF%201%2F2"
    assert tracking_url("redx", "R9") == "https://redx.com.bd/track-parcel/?trackingId=R9"
    assert tracking_url("pathao", "P1") is None  # its page also asks for the receiver's phone
    assert tracking_url("manual", "M1") is None
    assert tracking_url("steadfast", None) is None
    assert tracking_url("steadfast", "") is None


def test_no_tracking_link_for_a_pretend_courier(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "COURIERS_MODE", "fake")
    assert tracking_url("steadfast", "FAKE-1") is None


# ---------------------------------------------------------------------- products
async def test_the_product_list_has_the_category_and_the_code(db_session: AsyncSession) -> None:
    world = await world_with_price(db_session)
    page = await get_seller_catalog_for(db_session).list_products(world.context, None, None, 20)
    (row,) = page.items
    assert row.category_name == "Home Kitchen"
    assert row.sku and row.sku.startswith("SKU-")
    detail = await get_seller_catalog_for(db_session).get_product(world.context, row.id)
    assert (detail.category_name, detail.sku) == (row.category_name, row.sku)


def get_seller_catalog_for(session: AsyncSession):  # type: ignore[no-untyped-def]
    from app.modules.catalog.repository import CatalogRepository
    from app.modules.catalog.seller_service import SellerCatalogService
    from app.modules.sellers.dependencies import build_sellers_service

    return SellerCatalogService(
        CatalogRepository(session), build_catalog_service(session), build_sellers_service(session)
    )


async def test_saved_pictures_are_put_in_a_new_order_and_the_first_is_the_cover(
    db_session: AsyncSession,
) -> None:
    world = await world_with_price(db_session)
    catalog = build_catalog_service(db_session)
    for n in range(3):
        await catalog.add_image(
            world.mine.product_id, f"images/p{n}-800.webp", alt=f"p{n}", sort_order=n
        )
    service = get_seller_catalog_for(db_session)
    before = await service.get_product(world.context, world.mine.product_id)
    ids = [i.id for i in before.images]
    assert [i.alt for i in before.images] == ["p0", "p1", "p2"]
    after = await service.order_images(
        world.context, world.mine.product_id, [ids[2], ids[0], ids[1]]
    )
    assert [i.alt for i in after.images] == ["p2", "p0", "p1"]
    assert after.image_url is not None and after.image_url.endswith("p2-320.webp")
    # it must name every picture exactly once
    for wrong in ([ids[0]], [ids[0], ids[1], ids[1]], [*ids, uuid.uuid4()]):
        with pytest.raises(ImageOrderMismatch):
            await service.order_images(world.context, world.mine.product_id, wrong)


async def test_another_shop_cannot_order_my_pictures(db_session: AsyncSession) -> None:
    from app.modules.catalog.exceptions import ProductNotFound

    world = await world_with_price(db_session)
    with pytest.raises(ProductNotFound):
        await get_seller_catalog_for(db_session).order_images(
            world.other, world.mine.product_id, [uuid.uuid4()]
        )
    with pytest.raises(PermissionMissing):
        await get_seller_catalog_for(db_session).order_images(
            staff_context(world.context, orders=True), world.mine.product_id, [uuid.uuid4()]
        )


# ---------------------------------------------------------------------- payouts
@pytest.mark.parametrize(
    ("now", "weekday", "expected"),
    [
        # Dhaka is UTC+6. 2026-12-02 is a Wednesday.
        (datetime(2026, 12, 2, 6, 0, tzinfo=UTC), "sunday", date(2026, 12, 6)),
        (
            datetime(2026, 12, 2, 6, 0, tzinfo=UTC),
            "wednesday",
            date(2026, 12, 9),
        ),  # 12:00 here: today's run is over
        (
            datetime(2026, 12, 2, 3, 0, tzinfo=UTC),
            "wednesday",
            date(2026, 12, 2),
        ),  # 09:00 here: it is still to come
        (
            datetime(2026, 12, 2, 4, 0, tzinfo=UTC),
            "wednesday",
            date(2026, 12, 9),
        ),  # 10:00 sharp: it has started
        (
            datetime(2026, 12, 5, 19, 0, tzinfo=UTC),
            "sunday",
            date(2026, 12, 6),
        ),  # 01:00 Sunday there
        (datetime(2026, 12, 6, 3, 59, tzinfo=UTC), "sunday", date(2026, 12, 6)),
        (datetime(2026, 12, 2, 6, 0, tzinfo=UTC), "monday", date(2026, 12, 7)),
    ],
)
def test_the_next_payout_day(now: datetime, weekday: str, expected: date) -> None:
    assert next_payout_date(now, weekday, "Asia/Dhaka") == expected


async def test_the_balance_says_when_the_next_payout_is_and_what_is_on_its_way(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "PAYOUT_WEEKDAY", "friday")
    world = await world_with_price(db_session, 100_000)
    await set_shop(db_session, world.context.seller_id, commission_bps=1000)
    ledger = build_ledger_service(db_session)
    empty = await ledger.balance(world.context.seller_id)
    assert (empty.on_the_way_poisha, empty.on_the_way_orders) == (0, 0)
    assert empty.payout_weekday == "friday"
    assert empty.next_payout_date is not None and empty.next_payout_date.strftime("%A") == "Friday"
    # two orders not delivered yet (Tk 1,000 each, 10% commission), one delivered, one cancelled
    one = await placed(db_session, world)
    await placed(db_session, world)
    await advance(db_session, one, "confirmed", "packed")
    await delivered(db_session, world)
    gone = await placed(db_session, world)
    await advance(db_session, gone, "cancelled")
    balance = await ledger.balance(world.context.seller_id)
    assert (balance.on_the_way_poisha, balance.on_the_way_orders) == (180_000, 2)
    assert balance.on_the_way_display == "Tk 1,800"
    assert balance.total_poisha == 90_000  # only the delivered order is in the ledger


async def test_money_on_its_way_ends_when_the_parcel_is_delivered(db_session: AsyncSession) -> None:
    world = await world_with_price(db_session, 100_000)
    await set_shop(db_session, world.context.seller_id, commission_bps=1000)
    number = await placed(db_session, world)
    ledger = build_ledger_service(db_session)
    assert (await ledger.balance(world.context.seller_id)).on_the_way_orders == 1
    await advance(db_session, number, *TO_DOOR)
    assert (await ledger.balance(world.context.seller_id)).on_the_way_orders == 0


# ---------------------------------------------------------------------- returns
async def test_a_return_names_the_customer_and_the_shop_counts_its_requests(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.modules.returns import requests_service
    from app.modules.returns.tests.test_service import ask, at, world_with_parcel

    monkeypatch.setattr(requests_service, "utcnow", lambda: at(1))  # a day after the parcel came
    world, number, item = await world_with_parcel(db_session)
    returns = build_return_requests(db_session)
    summary = await returns.seller_summary(world.context)
    assert (summary.waiting_for_decision, summary.last_30_days) == (0, 0)
    detail = await ask(db_session, world, number, item, reason="changed_mind")
    assert detail.customer_name == "Rafiq Hasan"
    (row,) = (await returns.seller_list(world.context, None, None, 20)).items
    assert row.customer_name == "Rafiq Hasan"
    summary = await returns.seller_summary(world.context)
    assert (summary.waiting_for_decision, summary.last_30_days) == (1, 1)
    await returns.seller_decide(world.context, detail.number, False, "not allowed")
    summary = await returns.seller_summary(world.context)
    assert (summary.waiting_for_decision, summary.last_30_days) == (
        0,
        0,
    )  # a rejected one is not counted
    assert (await returns.seller_summary(world.other)).last_30_days == 0


async def test_return_summary_needs_the_orders_permission(db_session: AsyncSession) -> None:
    world = await world_with_price(db_session)
    with pytest.raises(PermissionMissing):
        await build_return_requests(db_session).seller_summary(
            staff_context(world.context, products=True)
        )


# ---------------------------------------------------------------------- through the real routes
async def test_the_new_routes_answer_through_http(db_session: AsyncSession, seller_user) -> None:  # type: ignore[no-untyped-def]
    world = await make_world(db_session, seller_user.user.id)
    await priced(db_session, world, 100_000)
    one = await placed(db_session, world)
    two = await placed(db_session, world)
    await advance(db_session, two, "confirmed")
    http = seller_user.client
    # several statuses, and words, in one call
    rows = (
        await http.get(
            "/api/v1/seller/orders", params=[("status", "pending"), ("status", "confirmed")]
        )
    ).json()
    assert {r["number"] for r in rows["items"]} == {one, two}
    rows = (
        await http.get("/api/v1/seller/orders", params={"status": "confirmed", "q": "rafiq"})
    ).json()
    assert [r["number"] for r in rows["items"]] == [two]
    assert rows["items"][0]["total_display"] == "Tk 1,060"
    assert (await http.get("/api/v1/seller/orders", params={"q": "x" * 61})).status_code == 422
    assert (
        await http.get("/api/v1/seller/orders", params={"status": "nonsense"})
    ).status_code == 422
    # the day-by-day sales and the summary of returns are routes of their own, not order or return numbers
    stats = (await http.get("/api/v1/seller/stats")).json()
    assert len(stats["last_7_days"]) == 7 and stats["last_7_days"][-1]["orders"] == 2
    summary = await http.get("/api/v1/seller/returns/summary")
    assert summary.status_code == 200 and summary.json() == {
        "waiting_for_decision": 0,
        "last_30_days": 0,
    }
    balance = (await http.get("/api/v1/seller/balance")).json()
    assert balance["on_the_way_orders"] == 2 and balance["next_payout_date"]
    # the list of products carries category and code
    product = (await http.get("/api/v1/seller/products")).json()["items"][0]
    assert product["category_name"] == "Home Kitchen" and product["sku"]


async def test_pictures_are_ordered_through_http(db_session: AsyncSession, seller_user) -> None:  # type: ignore[no-untyped-def]
    world = await make_world(db_session, seller_user.user.id)
    catalog = build_catalog_service(db_session)
    for n in range(2):
        await catalog.add_image(
            world.mine.product_id, f"images/q{n}-800.webp", alt=f"q{n}", sort_order=n
        )
    http = seller_user.client
    url = f"/api/v1/seller/products/{world.mine.product_id}"
    ids = [i["id"] for i in (await http.get(url)).json()["images"]]
    done = await http.put(f"{url}/images/order", json={"image_ids": ids[::-1]})
    assert done.status_code == 200 and [i["alt"] for i in done.json()["images"]] == ["q1", "q0"]
    bad = await http.put(f"{url}/images/order", json={"image_ids": ids[:1]})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "image_order_mismatch"
