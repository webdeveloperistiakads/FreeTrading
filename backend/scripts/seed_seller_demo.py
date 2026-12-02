"""A demo shop with a seller you can sign in as, for trying the Seller Center. Development only.

    uv run python -m scripts.seed              # first: the demo catalog (its photos are borrowed)
    uv run python -m scripts.seed_seller_demo  # safe to repeat: a shop that exists is left alone

It makes "Freya Demo Store" (verified, 1 owner, no password) with 8 products (one draft, two low
on stock, one at zero), a customer with an address, and orders in every status: new, confirmed,
packed with a courier booked, handed to the courier, delivered with ledger entries, cancelled.
It also makes one payout (paid), money still to pay out, and one open return request.
Everything goes through the real services, so prices, stock, commission and the ledger are the
real ones. The script refuses to run unless ENV is development.

Signing in as the seller: the shop owner has no password. On the log in page choose "one time code",
type the phone number below, and read the code from the worker's log (the fake SMS provider
prints the text there): `uv run celery -A app.workers.celery_app worker -P solo --loglevel=info`.

Phase: seller center, real API check
"""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.cache import delete_prefix
from app.core.config import get_settings
from app.core.permissions import Role
from app.db_models import load_all_models
from app.modules.admin.schemas import Staff
from app.modules.cart.dependencies import build_cart_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.catalog.schemas import ProductIn, VariantIn
from app.modules.checkout.dependencies import get_checkout_service
from app.modules.checkout.schemas import PlaceIn, QuoteIn
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.orders.dependencies import build_orders_service
from app.modules.returns.dependencies import build_return_requests
from app.modules.returns.schemas import ReturnIn, ReturnItemIn
from app.modules.sellers.dependencies import build_seller_accounts, get_seller_admin
from app.modules.sellers.models import SellerMember
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.schemas import PayoutAccountIn
from app.modules.sellers.service import SellersService
from app.modules.shipping.dependencies import build_shipments_service
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import AddressIn, CurrentUser
from app.modules.users.service import UsersService

SLUG = "freya-demo-store"
SHOP_NAME = "Freya Demo Store"
OWNER_PHONE = "+8801711000001"
CUSTOMERS = (
    ("Nusrat Jahan", "+8801711000011"),
    ("Tanvir Ahmed", "+8801711000012"),
    ("Mitu Rahman", "+8801711000013"),
)
# (stock, status) for the 8 products; they borrow the title, price and photos of catalog products.
STOCKS = (
    (24, "active"),
    (12, "active"),
    (40, "active"),
    (3, "active"),
    (4, "active"),
    (0, "active"),
    (18, "draft"),
    (60, "active"),
)
TO_DOOR = ("confirmed", "packed", "handed_to_courier", "out_for_delivery", "delivered")


class Refusal(SystemExit):
    pass


def users_service(session: AsyncSession) -> UsersService:
    return UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))


async def one(session: AsyncSession, query: str, **values: Any) -> Any:
    return await session.scalar(text(query), values)


async def make_user(
    session: AsyncSession, name: str, phone: str, roles: tuple[Role, ...]
) -> uuid.UUID:
    existing = await one(session, "SELECT id FROM users WHERE phone = :p", p=phone)
    if existing:
        return existing  # type: ignore[no-any-return]
    user = await users_service(session).create_user(
        name=name, phone=phone, email=None, password=None, phone_verified=True, roles=list(roles)
    )
    return user.id


async def make_address(
    session: AsyncSession, user_id: uuid.UUID, name: str, phone: str
) -> uuid.UUID:
    found = await one(session, "SELECT id FROM addresses WHERE user_id = :u LIMIT 1", u=user_id)
    if found:
        return found  # type: ignore[no-any-return]
    district = (
        await session.execute(
            text("SELECT d.id, d.division_id FROM districts d WHERE d.name_en = 'Dhaka' LIMIT 1")
        )
    ).one()
    upazila = await one(
        session,
        "SELECT id FROM upazilas WHERE district_id = :d AND is_inside_dhaka ORDER BY name_en LIMIT 1",
        d=district[0],
    )
    address = await users_service(session).add_address(
        user_id,
        AddressIn.model_validate(
            {
                "label": "Home",
                "recipient_name": name,
                "phone": "0" + phone[4:],
                "division_id": str(district[1]),
                "district_id": str(district[0]),
                "upazila_id": str(upazila) if upazila else None,
                "area": "Mirpur",
                "address_line": "House 12, Road 7, Section 10",
            }
        ),
    )
    return address.id


async def borrowed_products(session: AsyncSession) -> list[dict[str, Any]]:
    """Eight active catalog products of other shops, each with a photo, from different categories."""
    rows = (
        (
            await session.execute(
                text(
                    """
                SELECT DISTINCT ON (p.category_id) p.id, p.name, p.category_id, p.description,
                       v.price_poisha, v.compare_at_price_poisha,
                       (SELECT array_agg(i.key ORDER BY i.sort_order) FROM product_images i
                         WHERE i.product_id = p.id) AS keys
                  FROM products p
                  JOIN product_variants v ON v.product_id = p.id
                  JOIN sellers s ON s.id = p.seller_id
                 WHERE p.status = 'active' AND s.slug <> :slug AND s.slug NOT LIKE 'test-%' AND p.is_medicine = false
                   AND EXISTS (SELECT 1 FROM product_images i WHERE i.product_id = p.id)
                   AND v.price_poisha BETWEEN 30000 AND 400000
                 ORDER BY p.category_id, p.created_at
                """
                ),
                {"slug": SLUG},
            )
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows][:8]


async def make_shop(session: AsyncSession, owner_id: uuid.UUID) -> uuid.UUID:
    sellers = SellersService(SellersRepository(session))
    seller_id = await sellers.upsert_seller(
        SLUG,
        {
            "name": SHOP_NAME,
            "district": "Dhaka",
            "description": "A demo shop for trying the Seller Center.",
            "owner_user_id": owner_id,
            "status": "active",
            "is_active": True,
            "verified": True,
            "phone": "+8801711000001",
            "email": "demo-store@example.com",
            "pickup_name": "Rina Akter",
            "pickup_phone": "+8801711000001",
            "pickup_district": "Dhaka",
            "pickup_area": "Mirpur",
            "pickup_address": "House 3, Road 5, Mirpur 10",
            "commission_bps": 1000,
        },
    )
    if not await one(
        session,
        "SELECT 1 FROM seller_members WHERE seller_id = :s AND user_id = :u",
        s=seller_id,
        u=owner_id,
    ):
        session.add(
            SellerMember(seller_id=seller_id, user_id=owner_id, role="owner", permissions={})
        )
        await session.flush()
    await users_service(session).add_role(owner_id, Role.SELLER_OWNER)
    return seller_id


async def make_products(session: AsyncSession, seller_id: uuid.UUID) -> list[uuid.UUID]:
    catalog = build_catalog_service(session)
    made: list[uuid.UUID] = []
    sources = await borrowed_products(session)
    if len(sources) < len(STOCKS):
        raise Refusal(
            f"The catalog needs {len(STOCKS)} products with photos in different categories: run scripts.seed first."
        )
    for n, (source, (stock, status)) in enumerate(zip(sources, STOCKS, strict=True), 1):
        slug = f"demo-{n}-{uuid.uuid4().hex[:6]}"
        product_id = await catalog.create_product(
            ProductIn(
                seller_id=seller_id,
                category_id=source["category_id"],
                name=source["name"],
                slug=slug,
                description=source["description"] or "<p>Demo product.</p>",
                variants=[
                    VariantIn(
                        sku=f"DEMO-{n:03d}",
                        name="Standard",
                        price_poisha=source["price_poisha"],
                        compare_at_price_poisha=source["compare_at_price_poisha"],
                        stock=stock,
                        weight_grams=300,
                    )
                ],
            ),
            status=status,
        )
        for order, key in enumerate(source["keys"] or []):
            await catalog.add_image(product_id, key, alt=source["name"], sort_order=order)
        made.append(product_id)
    return made


async def place(
    session: AsyncSession,
    user_id: uuid.UUID,
    address_id: uuid.UUID,
    lines: list[tuple[uuid.UUID, int]],
) -> str:
    cart = build_cart_service(session)
    for variant_id, qty in lines:
        await cart.add_item(user_id, variant_id, qty)
    checkout = get_checkout_service(session)
    quote = await checkout.quote(user_id, QuoteIn(address_id=address_id))
    placed = await checkout.place(
        user_id,
        PlaceIn(address_id=address_id, expected_total_poisha=quote.total_poisha),
        uuid.uuid4().hex,
    )
    return f"{placed.order_number}-A"


async def advance(session: AsyncSession, number: str, *statuses: str) -> None:
    service = build_orders_service(session)
    for status in statuses:
        await service.move_status(number, status, actor_type="system")


async def age(session: AsyncSession, number: str, days: float, hours: float = 0) -> None:
    """Move an order's clock back so the dashboard has seven days of sales."""
    when = datetime.now(UTC) - timedelta(days=days, hours=hours)
    await session.execute(
        text(
            "UPDATE orders SET placed_at = :t WHERE id = (SELECT order_id FROM seller_orders WHERE number = :n)"
        ),
        {"t": when, "n": number},
    )
    await session.execute(
        text("UPDATE seller_orders SET created_at = :t WHERE number = :n"), {"t": when, "n": number}
    )
    session.expire_all()


async def deliver(session: AsyncSession, number: str, days_ago: float) -> None:
    await advance(session, number, *TO_DOOR)
    parcel = await one(session, "SELECT id FROM seller_orders WHERE number = :n", n=number)
    when = datetime.now(UTC) - timedelta(days=days_ago)
    await session.execute(
        text("UPDATE seller_orders SET cash_collected_at = :t WHERE id = :i"),
        {"t": when, "i": parcel},
    )
    session.expire_all()
    await build_ledger_service(session).record_delivery(parcel)


async def book(session: AsyncSession, context: Any, number: str, courier: str = "pathao") -> None:
    shipments = build_shipments_service(session)
    await shipments.book(context, number, courier)
    shipment_id = await one(
        session,
        "SELECT s.id FROM shipments s JOIN seller_orders o ON o.id = s.seller_order_id WHERE o.number = :n",
        n=number,
    )
    request = await shipments.claim_booking(shipment_id)
    if request is None:
        raise Refusal(f"The courier booking of {number} could not be claimed.")
    from app.integrations.couriers import get_courier

    await shipments.record_booking(shipment_id, await get_courier(courier).book(request))


async def build(session: AsyncSession) -> dict[str, Any]:
    owner_id = await make_user(session, "Rina Akter", OWNER_PHONE, (Role.CUSTOMER,))
    seller_id = await make_shop(session, owner_id)
    products = await make_products(session, seller_id)
    variants = []
    for product_id in products:
        variants.append(
            (await build_catalog_service(session).variant_ids_for_product(product_id))[0]
        )
    buyers = []
    for name, phone in CUSTOMERS:
        user_id = await make_user(session, name, phone, (Role.CUSTOMER,))
        buyers.append((user_id, await make_address(session, user_id, name, phone)))

    def buy(i: int) -> tuple[uuid.UUID, uuid.UUID]:
        return buyers[i % len(buyers)]

    # the seller's view of the shop, as the real API builds it
    user = CurrentUser(
        id=owner_id,
        name="Rina Akter",
        phone=OWNER_PHONE,
        email=None,
        roles=frozenset({"seller_owner"}),
        session_id=uuid.uuid4(),
    )
    context = await build_seller_accounts(session).context(user)
    # a staff record for the audit log only: it is not a user, it cannot sign in
    system = Staff(user_id=owner_id, role="admin", ip="127.0.0.1")

    # payout account the staff has checked
    accounts = build_seller_accounts(session)
    account = await accounts.add_payout_account(
        context,
        PayoutAccountIn(type="bkash", account_name="Rina Akter", account_number="01711000001"),
        ip=None,
    )
    await get_seller_admin(session).verify_payout_account(seller_id, account.id, system)

    done: dict[str, list[str]] = {}

    def note(kind: str, number: str) -> None:
        done.setdefault(kind, []).append(number)

    # delivered long ago: paid out in the first payout
    for k, (v, days) in enumerate(((0, 20.0), (1, 19.0), (2, 18.0))):
        number = await place(session, *buy(k), [(variants[v], 2)])
        await age(session, number, days)
        await deliver(session, number, days)
        note("delivered", number)
    ledger = build_ledger_service(session)
    created: list[tuple[uuid.UUID, int]] = []
    await ledger._pay_one(seller_id, datetime.now(UTC).date(), None, created)  # noqa: SLF001
    await session.commit()
    if created:
        payout_id = created[0][0]
        await ledger.mark_processing(payout_id, system)
        await ledger.mark_paid(payout_id, "BKASH-DEMO-0001", system)

    # delivered after the payout and past the return window: money the shop can ask for next
    number = await place(session, *buy(1), [(variants[2], 3)])
    await age(session, number, 9)
    await deliver(session, number, 9)
    note("delivered", number)

    # delivered this week: still inside the return window, so not yet payable
    for k, (v, days) in enumerate(((0, 5), (2, 3), (7, 2), (1, 1), (7, 0.3))):
        number = await place(session, *buy(k), [(variants[v], 1 + k % 2)])
        await age(session, number, days)
        await deliver(session, number, days)
        note("delivered", number)
        if k == 1:
            returned_number = number
    # on the way: handed to the courier, and out for delivery (tracking from the fake courier)
    number = await place(session, *buy(0), [(variants[7], 1)])
    await advance(session, number, "confirmed", "packed")
    await book(session, context, number)
    await age(session, number, 2)
    note("packed, courier booked", number)
    number = await place(session, *buy(1), [(variants[0], 1)])
    await advance(session, number, "confirmed", "packed")
    await book(session, context, number, "steadfast")
    await advance(session, number, "handed_to_courier")
    await age(session, number, 1.5)
    note("handed to courier", number)
    number = await place(session, *buy(2), [(variants[2], 1)])
    await advance(session, number, "confirmed", "packed", "handed_to_courier", "out_for_delivery")
    await age(session, number, 1)
    note("out for delivery", number)
    # waiting to be packed
    for k, v in enumerate((1, 7)):
        number = await place(session, *buy(k), [(variants[v], 1)])
        await advance(session, number, "confirmed")
        await age(session, number, 0.5)
        note("confirmed (to pack)", number)
    number = await place(session, *buy(2), [(variants[0], 1)])
    await advance(session, number, "confirmed", "packed")
    note("packed", number)
    # new
    for k, v in enumerate((2, 7, 1, 0)):
        number = await place(session, *buy(k), [(variants[v], 1 + (k == 1))])
        await age(session, number, 0, hours=k * 3)
        note("new", number)
    # cancelled by the shop
    number = await place(session, *buy(1), [(variants[1], 1)])
    await advance(session, number, "cancelled")
    await age(session, number, 4)
    note("cancelled", number)

    # one open return on a delivered order
    item = await one(
        session,
        "SELECT oi.id FROM order_items oi JOIN seller_orders so ON so.id = oi.seller_order_id WHERE so.number = :n",
        n=returned_number,
    )
    customer = await one(
        session,
        "SELECT o.user_id FROM orders o JOIN seller_orders so ON so.order_id = o.id WHERE so.number = :n",
        n=returned_number,
    )
    request = await build_return_requests(session).create(
        customer,
        ReturnIn(
            seller_order_number=returned_number,
            items=[ReturnItemIn(order_item_id=item, qty=1)],
            reason="changed_mind",
            description="The colour is not what I wanted.",
        ),
        uuid.uuid4().hex,
    )
    note("return request", request.number)
    # one product that already sold more than the stock moves shows in the low stock list
    return {"owner": OWNER_PHONE, "shop": SHOP_NAME, "orders": done}


async def _main() -> None:
    settings = get_settings()
    if settings.ENV != "development":
        raise Refusal("Refusing: this script only runs when ENV is development.")
    load_all_models()
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            if await one(session, "SELECT 1 FROM sellers WHERE slug = :s", s=SLUG):
                print(f"{SHOP_NAME} exists already. Seller phone {OWNER_PHONE} (one time code).")
                return
            if not await one(session, "SELECT 1 FROM products LIMIT 1"):
                raise Refusal("No catalog yet: run `uv run python -m scripts.seed` first.")
            summary = await build(session)
            await session.commit()
    finally:
        await engine.dispose()
    await delete_prefix("catalog:")
    print(f"Made {summary['shop']}. Sign in as the seller with phone {summary['owner']}.")
    print("  Log in page > one time code > that phone. The code is in the worker's log (fake SMS).")
    for kind, numbers in summary["orders"].items():
        print(
            f"  {kind}: {len(numbers)}  ({', '.join(numbers[:3])}{' ...' if len(numbers) > 3 else ''})"
        )


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
