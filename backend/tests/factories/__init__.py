"""Ready-made test data: users, a little geography, one time codes, CSRF headers.

Phase: 2
"""

import itertools
import re
import uuid
from dataclasses import dataclass

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.users.models import User
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService

# Written in the repository, so it protects nothing: only for databases that are thrown away.
DEFAULT_PASSWORD = "correct-horse-1"
_counter = itertools.count(10_000_000)


def next_phone() -> str:
    """A fresh valid Bangladesh mobile number in E.164 form."""
    return f"+88017{next(_counter)}"


def users_service(session: AsyncSession) -> UsersService:
    return UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))


def is_throwaway_database(name: str) -> bool:
    return name.endswith("_test") or any(mark in name for mark in ("scale", "load", "rehearsal"))


async def _refuse_default_password(session: AsyncSession) -> None:
    name = str(await session.scalar(text("SELECT current_database()")))
    if not is_throwaway_database(name):
        raise RuntimeError(
            f"The default test password is only for a throwaway database, not '{name}'."
        )


async def create_user(
    session: AsyncSession,
    *,
    name: str = "Test Customer",
    phone: str | None = None,
    email: str | None = None,
    password: str | None = DEFAULT_PASSWORD,
    roles: tuple[Role, ...] = (Role.CUSTOMER,),
    status: str = "active",
    phone_verified: bool = True,
) -> User:
    if password == DEFAULT_PASSWORD:
        await _refuse_default_password(session)
    user = await users_service(session).create_user(
        name=name,
        phone=phone or next_phone(),
        email=email,
        password=password,
        phone_verified=phone_verified,
        roles=list(roles),
    )
    if status != "active":
        user.status = status
        await session.flush()
    return user


@dataclass
class Geo:
    division_id: uuid.UUID
    dhaka_district_id: uuid.UUID
    other_district_id: uuid.UUID
    other_division_id: uuid.UUID
    north_id: uuid.UUID  # Dhaka North City Corporation (inside Dhaka)
    savar_id: uuid.UUID  # an upazila of Dhaka district that is NOT inside Dhaka
    other_upazila_id: uuid.UUID


async def seed_geo(session: AsyncSession) -> Geo:
    """Two divisions, two districts, a few upazilas and Dhaka neighbourhoods."""
    data = {
        "divisions": [
            {
                "name_en": "Dhaka",
                "name_bn": "ঢাকা",
                "bbs_code": "30",
                "districts": [
                    {
                        "name_en": "Dhaka",
                        "name_bn": "ঢাকা",
                        "bbs_code": "3026",
                        "upazilas": [{"name_en": "Savar", "name_bn": "সাভার", "bbs_code": "302656"}],
                    }
                ],
            },
            {
                "name_en": "Chattogram",
                "name_bn": "চট্টগ্রাম",
                "bbs_code": "20",
                "districts": [
                    {
                        "name_en": "Cumilla",
                        "name_bn": "কুমিল্লা",
                        "bbs_code": "2019",
                        "upazilas": [
                            {"name_en": "Debidwar", "name_bn": "দেবিদ্বার", "bbs_code": "201918"}
                        ],
                    }
                ],
            },
        ]
    }
    inside = {
        "extra_areas": {
            "Dhaka": [{"name_en": "Dhaka North City Corporation", "name_bn": "ঢাকা উত্তর"}]
        },
        "extra_areas_inside_dhaka": True,
    }
    areas = {
        "district": "Dhaka",
        "areas": [{"name": "Uttara", "under": "Dhaka North City Corporation"}],
    }
    locations = LocationsService(LocationsRepository(session))
    await locations.import_locations(data, inside, areas)
    divisions = {d.name_en: d for d in await locations.list_divisions()}
    dhaka = next(d for d in await locations.list_districts(divisions["Dhaka"].id))
    cumilla = next(d for d in await locations.list_districts(divisions["Chattogram"].id))
    dhaka_upazilas = {u.name_en: u for u in await locations.list_upazilas(dhaka.id)}
    cumilla_upazila = (await locations.list_upazilas(cumilla.id))[0]
    return Geo(
        division_id=divisions["Dhaka"].id,
        dhaka_district_id=dhaka.id,
        other_district_id=cumilla.id,
        other_division_id=divisions["Chattogram"].id,
        north_id=dhaka_upazilas["Dhaka North City Corporation"].id,
        savar_id=dhaka_upazilas["Savar"].id,
        other_upazila_id=cumilla_upazila.id,
    )


def address_payload(geo: Geo, **overrides: object) -> dict[str, object]:
    """A valid POST /me/addresses body (Uttara, Inside Dhaka)."""
    body: dict[str, object] = {
        "label": "Home",
        "recipient_name": "Rafiq Hasan",
        "phone": "01712345678",
        "division_id": str(geo.division_id),
        "district_id": str(geo.dhaka_district_id),
        "upazila_id": str(geo.north_id),
        "area": "Uttara",
        "address_line": "House 12, Road 7, Sector 4",
    }
    body.update(overrides)
    return body


def code_from_sms(text: str) -> str:
    match = re.search(r"code is (\d{6})", text)
    assert match, text  # noqa: S101
    return match.group(1)


def last_code(outbox: list[tuple[str, str]], phone: str) -> str:
    """The six digit code of the most recent SMS sent to this phone."""
    for to, body in reversed(outbox):
        if to == phone:
            return code_from_sms(body)
    raise AssertionError(f"no SMS was sent to {phone}")


def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    """What the website does: copy the freya_csrf cookie into the X-CSRF-Token header."""
    return {"X-CSRF-Token": client.cookies.get("freya_csrf") or ""}


# --------------------------------------------------------------------------- catalog
async def create_seller(
    session: AsyncSession, slug: str = "test-shop", **values: object
) -> uuid.UUID:
    from app.modules.sellers.repository import SellersRepository
    from app.modules.sellers.service import SellersService

    fields: dict[str, object] = {
        "name": slug.replace("-", " ").title(),
        "district": "Dhaka",
        **values,
    }
    return await SellersService(SellersRepository(session)).upsert_seller(slug, fields)


async def create_category(
    session: AsyncSession,
    slug: str,
    *,
    name: str | None = None,
    parent_id: uuid.UUID | None = None,
    **values: object,
) -> uuid.UUID:
    from app.modules.catalog.dependencies import build_catalog_service

    return await build_catalog_service(session).upsert_category(
        slug, name=name or slug.replace("-", " ").title(), parent_id=parent_id, **values
    )


async def create_product(
    session: AsyncSession,
    *,
    seller_id: uuid.UUID,
    category_id: uuid.UUID,
    name: str = "Test Product",
    price_poisha: int = 100_000,
    compare_at_poisha: int | None = None,
    stock: int = 10,
    status: str = "active",
    slug: str | None = None,
    **fields: object,
) -> uuid.UUID:
    """A product with one variant. `fields` can set rating_avg, rating_count, sold_count, tint ..."""
    from app.modules.catalog.dependencies import build_catalog_service
    from app.modules.catalog.schemas import ProductIn, VariantIn
    from app.modules.catalog.service import slugify

    service = build_catalog_service(session)
    product_slug = slug or slugify(name)
    ints = {
        k: fields.pop(k)
        for k in ("rating_avg", "rating_count", "sold_count", "created_at")
        if k in fields
    }
    product_id = await service.create_product(
        ProductIn(
            seller_id=seller_id,
            category_id=category_id,
            name=name,
            slug=product_slug,
            variants=[
                VariantIn(
                    sku=f"SKU-{product_slug}",
                    name="Standard",
                    price_poisha=price_poisha,
                    compare_at_price_poisha=compare_at_poisha,
                    stock=stock,
                )
            ],
            **fields,
        ),
        status=status,
    )
    if ints:
        await service.update_product(product_id, **ints)
    return product_id


# --------------------------------------------------------------------------- cart and orders
@dataclass
class Item:
    """A product made for a test, with its only variant."""

    product_id: uuid.UUID
    variant_id: uuid.UUID
    seller_id: uuid.UUID
    price_poisha: int


@dataclass
class Shop:
    """Two shops with one product each."""

    first: Item
    second: Item


async def create_item(
    session: AsyncSession,
    *,
    seller_id: uuid.UUID,
    category_id: uuid.UUID,
    name: str,
    price_poisha: int = 100_000,
    stock: int = 10,
    **fields: object,
) -> Item:
    from app.modules.catalog.dependencies import build_catalog_service

    product_id = await create_product(
        session,
        seller_id=seller_id,
        category_id=category_id,
        name=name,
        price_poisha=price_poisha,
        stock=stock,
        **fields,  # type: ignore[arg-type]
    )
    variants = await build_catalog_service(session).variant_ids_for_product(product_id)
    return Item(product_id, variants[0], seller_id, price_poisha)


async def create_shop(session: AsyncSession, *, stock: int = 10) -> Shop:
    """Kettle (Tk 650, shop one) and lamp (Tk 540, shop two), delivery zones included."""
    from app.modules.shipping.repository import ShippingRepository
    from app.modules.shipping.service import ShippingService

    await ShippingService(ShippingRepository(session)).sync_default_zones()
    one = await create_seller(session, "kettle-house")
    two = await create_seller(session, "lamp-corner")
    category = await create_category(session, "home-kitchen")
    return Shop(
        first=await create_item(
            session,
            seller_id=one,
            category_id=category,
            name="Steel kettle",
            price_poisha=65_000,
            stock=stock,
        ),
        second=await create_item(
            session,
            seller_id=two,
            category_id=category,
            name="Desk lamp",
            price_poisha=54_000,
            stock=stock,
        ),
    )


async def create_address(session: AsyncSession, user_id: uuid.UUID, geo: Geo) -> uuid.UUID:
    """A saved Inside Dhaka address."""
    from app.modules.users.schemas import AddressIn

    address = await users_service(session).add_address(
        user_id, AddressIn.model_validate(address_payload(geo))
    )
    return address.id


async def stock_of(session: AsyncSession, variant_id: uuid.UUID) -> tuple[int, int]:
    """(stock, reserved) as the database holds them now."""
    from sqlalchemy import text

    row = (
        await session.execute(
            text("SELECT stock, reserved FROM product_variants WHERE id = :id"), {"id": variant_id}
        )
    ).one()
    return int(row[0]), int(row[1])


async def create_shop_member(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    seller_id: uuid.UUID | None = None,
    role: str = "owner",
    permissions: dict[str, bool] | None = None,
    slug: str = "member-shop",
) -> uuid.UUID:
    """Make a person a member of a shop (a new active shop unless one is given)."""
    from app.modules.sellers.models import SellerMember

    if seller_id is None:
        seller_id = await create_seller(session, slug)
    session.add(
        SellerMember(seller_id=seller_id, user_id=user_id, role=role, permissions=permissions or {})
    )
    await session.flush()
    return seller_id
