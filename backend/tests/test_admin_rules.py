"""Rules behind the admin endpoints: refunds, accounts, catalog, marketing, pages and reports.

Phase: 6
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import database
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Role
from app.modules.admin.dependencies import build_admin_service, get_reports_service
from app.modules.admin.reports_service import safe_cell, to_csv
from app.modules.catalog.dependencies import get_catalog_admin, get_seller_catalog
from app.modules.catalog.exceptions import (
    BrandInUse,
    BrandNotFound,
    CategoryInUse,
    CategoryNotFound,
    InvalidParent,
    InvalidStatusChange,
    ProductNotFound,
    RejectionReasonRequired,
    SlugTaken,
)
from app.modules.catalog.schemas import BrandAdminIn, CategoryAdminIn
from app.modules.content.dependencies import get_content_admin
from app.modules.content.exceptions import (
    BannerNotFound,
    InvalidContent,
    PageNotFound,
    SectionNotFound,
)
from app.modules.content.repository import ContentRepository
from app.modules.content.schemas import BannerIn, PageEditIn, SectionIn
from app.modules.orders.dependencies import build_orders_service
from app.modules.orders.exceptions import NotCancellable, OrderNotFound
from app.modules.promotions.dependencies import get_promotions_admin
from app.modules.promotions.exceptions import (
    CouponCodeTaken,
    CouponNotFound,
    FlashSaleNotFound,
    InvalidPromotion,
)
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.schemas import CouponIn, FlashItemIn, FlashSaleIn
from app.modules.promotions.service import PromotionsService
from app.modules.returns.dependencies import build_returns_service
from app.modules.returns.exceptions import (
    NotDelivered,
    NotReturned,
    RefundClosed,
    RefundNotFound,
    TooMuch,
)
from app.modules.returns.schemas import RefundIn
from app.modules.sellers.dependencies import get_seller_admin
from app.modules.sellers.exceptions import (
    InvalidShopStatus,
    PayoutAccountNotFound,
    ShopNotFound,
)
from app.modules.users.dependencies import get_users_admin
from app.modules.users.exceptions import OwnAccount, UserNotFound
from app.modules.users.schemas import RolesIn
from conftest import LoggedIn
from tests.factories import DEFAULT_PASSWORD, create_user
from tests.factories.checkout import advance
from tests.factories.money import TO_DOOR, delivered, entries, placed, priced, staff
from tests.factories.seller import make_world, one, set_shop

KEY = "rule-key-0001"


def refund_of(number: str, item: uuid.UUID, **changes: Any) -> RefundIn:
    values: dict[str, Any] = {
        "seller_order_number": number,
        "order_item_id": item,
        "qty": 1,
        "amount_poisha": 1,
        "method": "cash",
        "reason": "Damaged",
        "item_returned": True,
    }
    return RefundIn(**{**values, **changes})


async def item_of(session: AsyncSession, number: str) -> uuid.UUID:
    return await one(
        session,
        "SELECT i.id FROM order_items i JOIN seller_orders o ON o.id = i.seller_order_id "
        "WHERE o.number = :n",
        n=number,
    )


async def test_refunds_only_for_what_was_paid_delivered_and_returned(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    await priced(db_session, world, 33_333)
    admin = await staff(db_session)
    returns = build_returns_service(db_session)
    waiting = await placed(db_session, world)
    with pytest.raises(NotDelivered):
        await returns.create(
            refund_of(waiting, await item_of(db_session, waiting)), admin, f"{KEY}a"
        )
    number = await placed(db_session, world, qty=3)  # Tk 999.99 of goods
    await advance(db_session, number, *TO_DOOR)
    item = await item_of(db_session, number)
    with pytest.raises(NotReturned):
        await returns.create(refund_of(number, item, item_returned=False), admin, f"{KEY}b")
    with pytest.raises(OrderNotFound):
        await returns.create(refund_of(number, uuid.uuid4()), admin, f"{KEY}c")
    with pytest.raises(OrderNotFound):
        await returns.create(refund_of("FT-000000-0000-A", item), admin, f"{KEY}d")
    with pytest.raises(TooMuch):  # one of three units is worth a third
        await returns.create(refund_of(number, item, amount_poisha=33_334), admin, f"{KEY}e")
    with pytest.raises(TooMuch):
        await returns.create(refund_of(number, item, qty=4), admin, f"{KEY}f")
    first = await returns.create(refund_of(number, item, amount_poisha=33_333), admin, f"{KEY}g")
    again = await returns.create(refund_of(number, item, amount_poisha=33_333), admin, f"{KEY}g")
    assert first.id == again.id
    assert await one(db_session, "SELECT count(*) FROM refunds") == 1
    with pytest.raises(AppError):  # the key cannot be reused for something else
        await returns.create(refund_of(number, item), admin, f"{KEY}g")
    rest = await returns.create(
        refund_of(number, item, qty=2, amount_poisha=66_666), admin, f"{KEY}h"
    )
    with pytest.raises(TooMuch):
        await returns.create(refund_of(number, item), admin, f"{KEY}i")
    # a cancelled refund frees its units; paying one charges the shop once
    await returns.cancel(rest.id, "Customer kept them", admin)
    assert (await entries(db_session, world.context.seller_id)) == []
    done = await returns.process(first.id, "CASH-1", admin)
    assert done.status == "processed" and done.processed_at
    assert await entries(db_session, world.context.seller_id) == [
        ("sale", 99_999),
        ("commission", -10_000),
        ("refund", -33_333),
        ("commission", 3_333),  # 10 percent of 33,333 is 3,333.3
    ]
    for change in (
        returns.process(first.id, "CASH-2", admin),
        returns.cancel(first.id, "no", admin),
        returns.process(rest.id, "CASH-3", admin),
    ):
        with pytest.raises(RefundClosed):
            await change
    with pytest.raises(RefundNotFound):
        await returns.get(uuid.uuid4())
    with pytest.raises(RefundNotFound):
        await returns.process(uuid.uuid4(), "CASH-4", admin)
    page = await returns.page(None, None, 1)
    older = await returns.page(None, page.next_cursor, 5)
    assert len(page.items) == 1 and len(older.items) == 1


async def test_a_voucher_lowers_what_can_be_refunded(db_session: AsyncSession) -> None:
    from tests.factories.checkout import fill, order

    world = await make_world(db_session)
    await priced(db_session, world, 100_000)
    await PromotionsService(PromotionsRepository(db_session)).create_coupon("LESS10", "percent", 10)
    await fill(db_session, world.buyer, (world.mine.variant_id, 1))
    number = f"{(await order(db_session, world.buyer, 'LESS10')).order_number}-A"
    await advance(db_session, number, *TO_DOOR)
    returns = build_returns_service(db_session)
    admin = await staff(db_session)
    item = await item_of(db_session, number)
    with pytest.raises(TooMuch) as refused:
        await returns.create(refund_of(number, item, amount_poisha=90_001), admin, f"{KEY}v")
    assert refused.value.details["amount_left_poisha"] == 90_000


async def test_admin_order_search_and_cancel(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    number = await placed(db_session, world)
    orders = build_orders_service(db_session)
    admin = await staff(db_session)
    phone = await one(db_session, "SELECT ship_phone FROM orders")
    for search in (number, number[:-2].lower(), phone, "0" + phone[4:]):
        found = await orders.admin_list(None, search, None, 5)
        assert [o.number for o in found.items] == [number[:-2]], search
    assert not (await orders.admin_list("delivered", None, None, 5)).items
    assert not (await orders.admin_list(None, "99999999", None, 5)).items
    await placed(db_session, world)
    page = await orders.admin_list(None, None, None, 1)
    assert len((await orders.admin_list(None, None, page.next_cursor, 5)).items) == 1
    detail = await orders.admin_get(number[:-2])
    assert detail.parcels[0].next_statuses == ["confirmed"] and detail.parcels[0].can_cancel
    await advance(db_session, number, "confirmed", "packed", "handed_to_courier")
    with pytest.raises(NotCancellable):
        await orders.admin_cancel(number[:-2], "too late", None, admin)
    for call in (orders.admin_get("FT-0"), orders.admin_cancel("FT-0", "why", None, admin)):
        with pytest.raises(OrderNotFound):
            await call


async def test_shop_decisions_start_from_the_right_status(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    shops = get_seller_admin(db_session)
    admin = await staff(db_session)
    seller = world.context.seller_id
    for action in ("approve", "reject", "reactivate"):
        with pytest.raises(InvalidShopStatus):
            await shops.decide(seller, action, admin, "x")
    with pytest.raises(ShopNotFound):
        await shops.detail(uuid.uuid4())
    with pytest.raises(PayoutAccountNotFound):
        await shops.verify_payout_account(seller, uuid.uuid4(), admin)
    detail = await shops.detail(seller)
    assert detail.kyc is None and detail.effective_commission_bps == 1000
    page = await shops.list_shops(None, None, None, 1)
    assert len((await shops.list_shops(None, None, page.next_cursor, 5)).items) == 1


async def test_shop_documents_come_as_short_lived_links(
    db_session: AsyncSession,
) -> None:
    world = await make_world(db_session)
    await db_session.execute(
        text(
            "INSERT INTO seller_kyc (id, seller_id, status, nid_front_key) VALUES "
            "(gen_random_uuid(), :s, 'in_review', 'private/kyc/x/front.jpg')"
        ),
        {"s": world.context.seller_id},
    )
    detail = await get_seller_admin(db_session).detail(world.context.seller_id)
    assert detail.kyc is not None and detail.kyc.nid_back_url is None
    assert detail.kyc.nid_front_url and "private/kyc/x/front.jpg" in detail.kyc.nid_front_url


async def test_accounts(db_session: AsyncSession, new_client: Any) -> None:
    users = get_users_admin(db_session)
    admin = await staff(db_session)
    person = await create_user(db_session, name="Salma", roles=(Role.CUSTOMER, Role.SELLER_OWNER))
    http: httpx.AsyncClient = new_client()
    login = {"identifier": person.phone, "password": DEFAULT_PASSWORD}
    assert (await http.post("/api/v1/auth/login", json=login)).status_code == 200
    assert (await users.detail(person.id)).active_sessions == 1
    blocked = await users.set_blocked(person.id, True, admin)
    assert blocked.status == "blocked" and blocked.active_sessions == 0
    assert (await http.get("/api/v1/me")).status_code in (401, 403)
    assert (await http.post("/api/v1/auth/login", json=login)).status_code == 403
    await users.set_blocked(person.id, False, admin)
    assert (await http.post("/api/v1/auth/login", json=login)).status_code == 200
    assert (await users.reset_sessions(person.id, admin)).active_sessions == 0
    changed = await users.set_roles(person.id, RolesIn(roles=["support"]), admin)
    assert sorted(changed.roles) == ["seller_owner", "support"]  # the shop role stays
    assert [u.name for u in (await users.search(None, "support", None, 5)).items] == ["Salma"]
    assert (await users.search(person.phone, None, None, 5)).items[0].id == person.id
    page = await users.search(None, None, None, 1)
    assert (await users.search(None, None, page.next_cursor, 5)).items
    for call in (
        users.set_blocked(admin.user_id, True, admin),
        users.reset_sessions(admin.user_id, admin),
        users.set_roles(admin.user_id, RolesIn(roles=[]), admin),
    ):
        with pytest.raises(OwnAccount):
            await call
    with pytest.raises(UserNotFound):
        await users.detail(uuid.uuid4())


async def test_categories_brands_and_moderation(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    catalog = get_catalog_admin(db_session)
    admin = await staff(db_session)
    top = await catalog.save_category(CategoryAdminIn(name="Home", slug="home-x"), admin)
    child = await catalog.save_category(
        CategoryAdminIn(name="Pots", slug="pots", parent_id=top.id), admin
    )
    with pytest.raises(SlugTaken):
        await catalog.save_category(CategoryAdminIn(name="Again", slug="pots"), admin)
    with pytest.raises(InvalidParent):
        await catalog.save_category(
            CategoryAdminIn(name="Home", slug="home-x", parent_id=child.id), admin, top.id
        )
    with pytest.raises(CategoryNotFound):
        await catalog.save_category(
            CategoryAdminIn(name="Lost", slug="lost", parent_id=uuid.uuid4()), admin
        )
    with pytest.raises(CategoryInUse):  # it has a sub category
        await catalog.remove_category(top.id, admin)
    used = await get_seller_catalog(db_session).get_product(world.context, world.mine.product_id)
    with pytest.raises(CategoryInUse):  # it has products
        await catalog.remove_category(used.category_id, admin)
    await catalog.remove_category(child.id, admin)
    await catalog.remove_category(top.id, admin)
    hidden = {c.slug: c.is_active for c in await catalog.categories()}
    assert hidden["pots"] is False and hidden["home-x"] is False
    for call in (
        catalog.save_category(CategoryAdminIn(name="No", slug="no"), admin, uuid.uuid4()),
        catalog.remove_category(uuid.uuid4(), admin),
    ):
        with pytest.raises(CategoryNotFound):
            await call

    brand = await catalog.save_brand(BrandAdminIn(name="Acme", slug="acme"), admin)
    with pytest.raises(SlugTaken):
        await catalog.save_brand(BrandAdminIn(name="Other", slug="acme"), admin)
    await db_session.execute(
        text("UPDATE products SET brand_id = :b WHERE id = :p"),
        {"b": brand.id, "p": world.mine.product_id},
    )
    with pytest.raises(BrandInUse):
        await catalog.remove_brand(brand.id, admin)
    spare = await catalog.save_brand(BrandAdminIn(name="Spare", slug="spare"), admin)
    await catalog.remove_brand(spare.id, admin)
    assert [b.slug for b in await catalog.brands()] == ["acme"]
    for gone in (
        catalog.remove_brand(spare.id, admin),
        catalog.save_brand(BrandAdminIn(name="No", slug="no"), admin, spare.id),
    ):
        with pytest.raises(BrandNotFound):
            await gone

    product = world.mine.product_id
    with pytest.raises(InvalidStatusChange):  # already on sale: not in the queue
        await catalog.decide(product, "active", admin)
    await catalog.decide(product, "archived", admin)
    await catalog.catalog.set_status(product, "draft")
    await catalog.catalog.set_status(product, "pending_review")
    with pytest.raises(RejectionReasonRequired):
        await catalog.decide(product, "rejected", admin, " ")
    for missing in (catalog.product(uuid.uuid4()), catalog.decide(uuid.uuid4(), "active", admin)):
        with pytest.raises(ProductNotFound):
            await missing
    rows = await catalog.products(None, None, None, 1)
    assert rows.next_cursor and (await catalog.products(None, None, rows.next_cursor, 5)).items
    found = (await catalog.products(None, "kett", None, 5)).items
    assert len(found) == 1 and "kettle" in found[0].name.lower()


async def test_flash_sales_and_vouchers(db_session: AsyncSession, fake_redis: Any) -> None:
    from app.modules.promotions.events import register_event_handlers
    from app.modules.promotions.service import flash_counter_key

    register_event_handlers()
    world = await make_world(db_session)
    promos = get_promotions_admin(db_session)
    admin = await staff(db_session)
    now = datetime.now(UTC)
    mine = FlashItemIn(variant_id=world.mine.variant_id, sale_price_poisha=100, stock_limit=5)
    other = FlashItemIn(variant_id=world.theirs.variant_id, sale_price_poisha=100, stock_limit=5)

    def sale(*items: FlashItemIn, **changes: Any) -> FlashSaleIn:
        values: dict[str, Any] = {
            "title": "Sale",
            "starts_at": now,
            "ends_at": now + timedelta(hours=1),
            "items": list(items),
        }
        return FlashSaleIn(**{**values, **changes})

    for bad in (
        sale(mine, ends_at=now),
        sale(mine, mine),
        sale(mine.model_copy(update={"variant_id": uuid.uuid4()})),
        sale(mine.model_copy(update={"sale_price_poisha": 10_000_000})),
    ):
        with pytest.raises(InvalidPromotion):
            await promos.save_sale(bad, admin)
    made = await promos.save_sale(sale(mine, other), admin)
    await db_session.execute(
        text("UPDATE flash_sale_items SET sold = 3 WHERE variant_id = :v"),
        {"v": world.mine.variant_id},
    )
    item_id = await one(
        db_session,
        "SELECT id FROM flash_sale_items WHERE variant_id = :v",
        v=world.mine.variant_id,
    )
    await fake_redis.set(flash_counter_key(item_id), 99)
    with pytest.raises(InvalidPromotion):  # sold items stay
        await promos.save_sale(sale(other), admin, made.id)
    changed = await promos.save_sale(
        sale(mine.model_copy(update={"stock_limit": 1})), admin, made.id
    )
    assert [(i.stock_limit, i.sold) for i in changed.items] == [(3, 3)]
    assert await fake_redis.get(flash_counter_key(item_id)) is None
    for gone in (
        promos.save_sale(sale(mine), admin, uuid.uuid4()),
        promos.stop_sale(uuid.uuid4(), admin),
    ):
        with pytest.raises(FlashSaleNotFound):
            await gone

    coupon = CouponIn(code="new5", type="fixed", value=500, seller_id=world.context.seller_id)
    made_coupon = await promos.save_coupon(coupon, admin)
    assert made_coupon.code == "NEW5" and made_coupon.used == 0
    with pytest.raises(CouponCodeTaken):
        await promos.save_coupon(coupon, admin)
    for bad_coupon in (
        CouponIn(code="big", type="percent", value=101),
        CouponIn(code="time", type="fixed", value=1, starts_at=now, ends_at=now),
    ):
        with pytest.raises(InvalidPromotion):
            await promos.save_coupon(bad_coupon, admin)
    with pytest.raises(ShopNotFound):
        await promos.save_coupon(
            coupon.model_copy(update={"code": "x99", "seller_id": uuid.uuid4()}), admin
        )
    for lost in (
        promos.save_coupon(coupon, admin, uuid.uuid4()),
        promos.stop_coupon(uuid.uuid4(), admin),
    ):
        with pytest.raises(CouponNotFound):
            await lost


async def test_pages_banners_and_sections(db_session: AsyncSession) -> None:
    content = get_content_admin(db_session)
    admin = await staff(db_session)
    await ContentRepository(db_session).upsert_page("terms", "Terms", {"meta": {}, "text": []})
    for bad in (
        PageEditIn(title="Terms", body={"meta": {}}),  # a part is missing
        PageEditIn(title="Terms", body={"meta": {}, "text": ["x" * 300_000]}),
    ):
        with pytest.raises(InvalidContent):
            await content.save_page("terms", bad, admin)
    saved = await content.save_page(
        "terms", PageEditIn(title="Our terms", body={"meta": {}, "text": ["a"]}), admin
    )
    assert saved.title == "Our terms" and saved.body["text"] == ["a"]
    for missing in (
        content.page("nope"),
        content.save_page("nope", PageEditIn(title="No", body={}), admin),
    ):
        with pytest.raises(PageNotFound):
            await missing
    now = datetime.now(UTC)
    for banner in (
        BannerIn(placement="home_hero", title="Hi", starts_at=now, ends_at=now),
        BannerIn(placement="home_hero", title="Hi", extra={"pill": "x" * 5000}),
    ):
        with pytest.raises(InvalidContent):
            await content.save_banner(banner, admin)
    with pytest.raises(BannerNotFound):
        await content.remove_banner(uuid.uuid4(), admin)
    with pytest.raises(BannerNotFound):
        await content.save_banner(BannerIn(placement="home_hero", title="Hi"), admin, uuid.uuid4())
    with pytest.raises(InvalidContent):
        await content.save_section(SectionIn(type="category", title="Pots"), admin)
    part = await content.save_section(
        SectionIn(type="category", title="Pots", category="pots"), admin
    )
    assert part.category == "pots"
    await content.remove_section(part.id, admin)
    assert await content.sections() == []
    for lost in (
        content.remove_section(part.id, admin),
        content.save_section(SectionIn(type="new_arrivals", title="New"), admin, part.id),
    ):
        with pytest.raises(SectionNotFound):
            await lost


async def test_audit_filters(db_session: AsyncSession) -> None:
    audit = build_admin_service(db_session)
    admin = await staff(db_session)
    for n in range(3):
        await audit.record_audit(
            action="thing.change",
            entity_type="thing",
            entity_id=str(n),
            actor_user_id=admin.user_id,
            actor_role="admin",
        )
    today = date.today()
    page = await audit.audit_page(
        actor_user_id=admin.user_id, action="thing.change", since=today, until=today, limit=2
    )
    assert len(page.items) == 2 and page.next_cursor
    rest = await audit.audit_page(entity_type="thing", cursor=page.next_cursor)
    assert len(rest.items) == 1
    assert len((await audit.audit_page(entity_type="thing", entity_id="1")).items) == 1
    assert not (await audit.audit_page(since=today + timedelta(days=2))).items


async def test_report_figures(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    await priced(db_session, world, 100_000)
    await delivered(db_session, world, qty=2)
    cancelled = await placed(db_session, world)
    await advance(db_session, cancelled, "cancelled")
    reports = await get_reports_service(db_session)
    summary = await reports.summary(None, None)
    assert summary.orders == 2 and summary.parcels == 2
    assert summary.gmv_poisha == 206_000  # the delivered order with its Tk 60 fee
    assert summary.commission_poisha == 20_000
    assert (summary.delivered_rate, summary.cancelled_rate) == (50.0, 50.0)
    assert summary.top_sellers[0].sales_poisha == 200_000
    assert summary.top_categories[0].sales_poisha == 200_000
    assert (await reports.orders_csv(None, None)).count("\n") == 3
    assert "sale" in await reports.ledger_csv(None, None)
    empty = await reports.summary(date(2020, 1, 1), date(2020, 1, 2))
    assert empty.orders == 0 and empty.delivered_rate == 0.0
    for since, until in ((date(2026, 2, 1), date(2026, 1, 1)), (date(2020, 1, 1), None)):
        with pytest.raises(AppError):
            reports.period(since, until)


def test_csv_cells_cannot_run_as_formulas() -> None:
    assert safe_cell("=1+1") == "'=1+1" and safe_cell("@x") == "'@x" and safe_cell(-5) == -5
    assert to_csv(["a"], [["+cmd"]]).splitlines() == ["a", "'+cmd"]


async def test_reports_read_from_the_replica_when_there_is_one(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    chosen = [s async for s in database.get_read_db(db_session)]
    assert chosen == [db_session]

    class Replica:
        async def __aenter__(self) -> str:
            return "replica"

        async def __aexit__(self, *exc: object) -> None:
            return None

    monkeypatch.setattr(database, "ReadSessionLocal", lambda: Replica())
    monkeypatch.setattr(database, "replica", None)  # the gate has its own tests
    assert [s async for s in database.get_read_db(db_session)] == ["replica"]
    assert get_settings().DATABASE_READ_URL == ""


@pytest.mark.usefixtures("plans_on")
async def test_public_plans_and_the_seller_money_endpoints(
    db_client: httpx.AsyncClient, seller_user: LoggedIn, db_session: AsyncSession
) -> None:
    from app.modules.sellers.dependencies import build_plans_service
    from app.modules.sellers.schemas import PlanIn

    plan = await build_plans_service(db_session).save_plan(
        PlanIn(name="Growth", monthly_fee_poisha=100, commission_bps=500), await staff(db_session)
    )
    assert (await db_client.get("/api/v1/seller-plans")).json()[0]["name"] == "Growth"
    s = "/api/v1/seller"
    calls: list[tuple[str, str, Any]] = [
        ("GET", f"{s}/balance", None),
        ("GET", f"{s}/ledger", None),
        ("GET", f"{s}/payouts", None),
        ("GET", f"{s}/plans", None),
        ("POST", f"{s}/subscription", {"plan_id": str(plan.id)}),
    ]
    guest = httpx.AsyncClient(transport=db_client._transport, base_url="http://test")
    for method, url, body in calls:
        r = await guest.request(method, url, json=body, headers={"X-CSRF-Token": "x"})
        assert r.status_code in (401, 403), url
        r = await seller_user.client.request(method, url, json=body)
        assert r.status_code == 403 and r.json()["error"]["code"] == "not_a_seller", url
    await guest.aclose()
    world = await make_world(db_session, seller_user.user.id)
    await set_shop(db_session, world.context.seller_id, status="active")
    for method, url, body in calls:
        r = await seller_user.client.request(method, url, json=body)
        assert r.status_code == (201 if method == "POST" else 200), f"{url}: {r.text}"
    assert (await seller_user.client.get(f"{s}/balance")).json()["total_poisha"] == -100
    mine = (await seller_user.client.get(f"{s}/plans")).json()
    assert mine["current_plan_id"] == str(plan.id) and mine["commission_bps"] == 500
    for url in (f"{s}/ledger?type=gift", f"{s}/ledger?from=x", f"{s}/payouts?limit=0"):
        assert (await seller_user.client.get(url)).status_code == 422, url
    r = await seller_user.client.post(f"{s}/subscription", json={"plan_id": "nope"})
    assert r.status_code == 422


async def test_seller_money_guests(db_client: httpx.AsyncClient) -> None:
    for url in ("balance", "ledger", "payouts", "plans"):
        assert (await db_client.get(f"/api/v1/seller/{url}")).status_code == 401
    r = await db_client.post("/api/v1/seller/subscription", json={"plan_id": str(uuid.uuid4())})
    assert r.status_code == 401
