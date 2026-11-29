"""Make the test shoppers, stock and the flash sale product for a load test.

    uv run python -m scripts.loadtest.prepare --shoppers 600 --out loadtest.json

Only ever on a throwaway database: it refuses a name without "load" or "scale", and any
ENV but development. Run it again before every flash sale test (it puts the 50 items back).

Phase: 8
"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.permissions import Role
from app.db_models import load_all_models
from app.modules.users.dependencies import build_users_service
from app.modules.users.schemas import AddressIn
from scripts.with_database import is_throwaway

PASSWORD = "load-test-password-1"  # noqa: S105 (a throwaway database)  # nosec B105
FLASH_ITEMS = 50
STOCK = 100_000


def check_safe() -> str:
    settings = get_settings()
    name = make_url(settings.DATABASE_URL).database or ""
    if settings.ENV != "development" or not is_throwaway(name):
        raise SystemExit(
            f"Refusing: use a development database with 'load' or 'scale' in its name, not {name}"
        )
    return settings.DATABASE_URL


async def shoppers(session: AsyncSession, count: int) -> list[dict[str, str]]:
    users = build_users_service(session)
    place = (
        await session.execute(
            text(
                "SELECT d.division_id, d.id, u.id, u.name_en FROM districts d "
                "JOIN upazilas u ON u.district_id = d.id WHERE d.name_en = 'Dhaka' "
                "ORDER BY u.name_en LIMIT 1"
            )
        )
    ).one()
    made: list[dict[str, str]] = []
    for n in range(count):
        local = f"019{n:08d}"
        user = await users.get_by_phone(f"+88{local}")
        if user is None:
            user = await users.create_user(
                name=f"Load Shopper {n}",
                phone=f"+88{local}",
                email=None,
                password=PASSWORD,
                phone_verified=True,
                roles=[Role.CUSTOMER],
            )
        saved = await users.list_addresses(user.id)
        if saved:
            address_id = saved[0].id
        else:
            address = AddressIn(
                label="Home",
                recipient_name="Load Shopper",
                phone=local,
                division_id=place[0],
                district_id=place[1],
                upazila_id=place[2],
                area=place[3],
                address_line="House 1, Road 1",
            )
            address_id = (await users.add_address(user.id, address)).id
        await session.execute(
            text(
                "DELETE FROM cart_items WHERE cart_id IN (SELECT id FROM carts WHERE user_id = :u)"
            ),
            {"u": user.id},
        )
        made.append({"phone": local, "address_id": str(address_id)})
    return made


async def catalog(session: AsyncSession) -> dict[str, Any]:
    """Plenty of stock for the normal load, and one product with exactly 50 pieces."""
    rows = (
        await session.execute(
            text(
                "SELECT p.slug, v.id, p.id, p.name FROM products p "
                "JOIN product_variants v ON v.product_id = p.id "
                "JOIN sellers s ON s.id = p.seller_id "
                "WHERE p.status = 'active' AND p.deleted_at IS NULL AND NOT p.is_medicine "
                "AND NOT p.needs_prescription AND v.is_active AND s.status = 'active' "
                "AND NOT EXISTS (SELECT 1 FROM flash_sale_items f WHERE f.variant_id = v.id) "
                "ORDER BY p.slug, v.id"
            )
        )
    ).all()
    flash, normal = rows[0], [r for r in rows[1:] if r[0] != rows[0][0]]
    await session.execute(
        text("UPDATE product_variants SET stock = :s + reserved WHERE id = ANY(:ids)"),
        {"s": STOCK, "ids": [r[1] for r in normal]},
    )
    await session.execute(
        text("UPDATE product_variants SET stock = :s + reserved WHERE id = :id"),
        {"s": FLASH_ITEMS, "id": flash[1]},
    )
    # ... on sale in the running flash sale too, one piece for each buyer
    await session.execute(
        text(
            "INSERT INTO flash_sale_items "
            "(id, flash_sale_id, variant_id, sale_price_poisha, stock_limit, per_user_limit) "
            "SELECT gen_random_uuid(), f.id, v.id, v.price_poisha / 2, :n, 1 "
            "FROM flash_sales f, product_variants v WHERE v.id = :id AND f.is_active "
            "AND now() BETWEEN f.starts_at AND f.ends_at ORDER BY f.ends_at DESC LIMIT 1"
        ),
        {"id": flash[1], "n": FLASH_ITEMS},
    )
    reserved = await session.scalar(
        text("SELECT reserved FROM product_variants WHERE id = :id"), {"id": flash[1]}
    )
    words = sorted({w.lower() for r in normal for w in r[3].split() if len(w) > 3 and w.isalpha()})
    return {
        "products": sorted({r[0] for r in normal}),
        "variants": [str(r[1]) for r in normal],
        "search_words": words[:60],
        "flash": {
            "variant_id": str(flash[1]),
            "slug": flash[0],
            "items": FLASH_ITEMS,
            "reserved_before": reserved,
        },
    }


async def run(count: int) -> dict[str, Any]:
    url = check_safe()
    load_all_models()
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            data = await catalog(session)
            data["shoppers"] = await shoppers(session, count)
            data["password"] = PASSWORD
            await session.commit()
    finally:
        await engine.dispose()
    return data


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--shoppers", type=int, default=600)
    parser.add_argument("--out", type=Path, default=Path("loadtest.json"))
    args = parser.parse_args()
    data = asyncio.run(run(args.shoppers))
    args.out.write_text(json.dumps(data), encoding="utf-8")
    print(
        f"{args.shoppers} shoppers, {len(data['variants'])} variants in stock, "
        f"{FLASH_ITEMS} flash items on {data['flash']['slug']} -> {args.out}"
    )


if __name__ == "__main__":
    main()
