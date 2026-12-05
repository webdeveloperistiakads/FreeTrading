"""Load the storefront's mock catalog into the database, so the site looks the same with real data.

Reads scripts/data/catalog_seed.json (made from the frontend mock by `node scripts/dump-catalog-seed.mjs`
in frontend/). It creates the shops, categories (with sub-categories), products (variants, pictures,
specs), the hero banners, the home sections, the running flash sale and the 14 footer pages.
Pictures are the files in the frontend's public/images folder (their keys, served by the site itself).

Run with: uv run python -m scripts.seed          (safe to repeat; products that exist are left alone)

Phase: 3
"""

import asyncio
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.cache import delete_prefix
from app.core.config import get_settings
from app.core.money import bdt_to_poisha
from app.db_models import load_all_models
from app.modules.admin.dependencies import build_admin_service
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.catalog.schemas import AttributeOut, ProductIn, VariantIn
from app.modules.content.repository import ContentRepository
from app.modules.content.service import ContentService
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.schemas import PlanFeatures, PlanIn
from app.modules.sellers.service import PlansService, SellersService
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService

DATA = Path(__file__).parent / "data" / "catalog_seed.json"
FLASH_TITLE = "Flash sale"
FLASH_DAYS = 3
# Stands for the domain of SITE_URL in the footer page texts.
DOMAIN_MARK = "{SITE_DOMAIN}"


def key_of(path: str | None) -> str | None:
    """/images/products/a.jpg -> images/products/a.jpg (the key under the storefront's public folder)."""
    return path.lstrip("/") if path else None


async def load_pages(content: ContentService, pages: list[dict[str, Any]]) -> None:
    """Write the footer pages. Company details stay as tokens: they are filled in when read."""
    domain = get_settings().site_domain
    for page in pages:
        body = json.loads(json.dumps(page["body"]).replace(DOMAIN_MARK, domain))
        await content.upsert_page(page["slug"], page["title"], body)


async def run_pages(session: AsyncSession) -> int:
    """Only the footer pages (--pages-only): safe on a real database that has no demo data.
    It replaces edits made to these pages in the admin panel."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    content = ContentService(
        ContentRepository(session),
        build_catalog_service(session),
        PromotionsService(PromotionsRepository(session)),
        ShippingService(ShippingRepository(session)),
    )
    await load_pages(content, data["pages"])
    await delete_prefix("content:")
    return len(data["pages"])


def description_html(about: list[str] | None) -> str:
    if not about:
        return ""
    items = "".join(f"<li>{a}</li>" for a in about)
    return f"<ul>{items}</ul>"


def _plan(
    order: int,
    name: str,
    fee_taka: int,
    commission_bps: int,
    limit: int | None,
    tagline: str,
    included: list[str],
    excluded: list[str],
    badge: str = "",
) -> PlanIn:
    return PlanIn(
        name=name,
        monthly_fee_poisha=fee_taka * 100,
        commission_bps=commission_bps,
        product_limit=limit,
        features=PlanFeatures(tagline=tagline, badge=badge, included=included, excluded=excluded),
        sort_order=order,
    )


# The plans the site's plans page showed before they came from the database.
DEMO_PLANS = [
    _plan(
        0,
        "Starter",
        0,
        800,
        50,
        "For new shops getting started.",
        ["Up to 50 products", "Weekly payouts", "Standard support", "Seller Center app"],
        ["Featured listings", "Ads credit"],
    ),
    _plan(
        1,
        "Growth",
        1199,
        500,
        500,
        "For shops with regular orders.",
        [
            "Up to 500 products",
            "Weekly payouts",
            "Priority support",
            "2 featured listings a month",
            "Sales reports",
        ],
        ["Ads credit"],
        badge="MOST POPULAR",
    ),
    _plan(
        2,
        "Pro",
        3999,
        300,
        None,
        "For brands and big sellers.",
        [
            "Unlimited products",
            "Payouts every 3 days",
            "A personal account manager",
            "10 featured listings a month",
            "\u09f32,000 ads credit a month",
        ],
        [],
    ),
]


def slug_of(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


async def run(session: AsyncSession, data: dict[str, Any] | None = None) -> dict[str, int]:
    data = data or json.loads(DATA.read_text(encoding="utf-8"))
    catalog = build_catalog_service(session)
    sellers = SellersService(SellersRepository(session))
    promotions = PromotionsService(PromotionsRepository(session))
    shipping = ShippingService(ShippingRepository(session))
    content = ContentService(ContentRepository(session), catalog, promotions, shipping)
    await shipping.sync_default_zones()

    # shops
    seller_ids = {}
    for s in data["sellers"]:
        seller_ids[s["slug"]] = await sellers.upsert_seller(
            s["slug"],
            {
                "name": s["name"],
                "district": s.get("district"),
                "verified": s.get("verified", True),
                "ships_in_48h_pct": s.get("shipsIn48hPct", 0),
                "return_rate_pct": s.get("returnRatePct", 0),
                "logo_key": key_of(data["sellerImages"].get(s["slug"])),
            },
        )

    if get_settings().PLANS_ENABLED:  # no plans are offered at launch
        plans = PlansService(SellersRepository(session), build_admin_service(session))
        for plan in DEMO_PLANS:
            await plans.seed_plan(plan)

    # categories and their sub-categories
    category_ids: dict[str, Any] = {}
    sub_ids: dict[tuple[str, str], Any] = {}
    for order, c in enumerate(data["categories"]):
        parent = await catalog.upsert_category(
            c["slug"],
            name=c["name"],
            icon_key=c.get("icon"),
            image_key=key_of(data["categoryImages"].get(c["slug"])),
            tint=c.get("tint", "sand"),
            show_in_nav=bool(c.get("showInNav")),
            sort_order=order,
            parent_id=None,
        )
        category_ids[c["slug"]] = parent
        for sub_order, sub_name in enumerate(c.get("subcategories", [])):
            sub_slug = f"{c['slug']}-{slug_of(sub_name)}"
            sub_ids[(c["slug"], sub_name)] = await catalog.upsert_category(
                sub_slug,
                name=sub_name,
                tint=c.get("tint", "sand"),
                sort_order=sub_order,
                parent_id=parent,
            )

    # products
    created = skipped = 0
    first_variant: dict[str, Any] = {}
    for p in data["products"]:
        existing = await catalog.product_id_for_slug(p["slug"])
        if existing:
            skipped += 1
            variant_ids = await catalog.variant_ids_for_product(existing)
            first_variant[p["slug"]] = variant_ids[0] if variant_ids else None
            continue
        flash = p.get("flash")
        # A flash product's normal price is the old price; the flash sale carries the lower price.
        base_price = p["oldPrice"] if flash and p.get("oldPrice") else p["price"]
        compare = None if flash else p.get("oldPrice")
        stock = (flash["left"] + flash["sold"]) if flash else 100
        variants = p.get("variants") or [{"id": "default", "label": "Standard"}]
        product_id = await catalog.create_product(
            ProductIn(
                seller_id=seller_ids[p["sellerSlug"]],
                category_id=sub_ids.get(
                    (p["categorySlug"], p.get("subcategory") or ""), category_ids[p["categorySlug"]]
                ),
                name=p["title"],
                slug=p["slug"],
                description=description_html(p.get("about")),
                is_medicine=p["categorySlug"] == "medicine",
                needs_prescription=bool(p.get("rx")),
                return_days=p.get("returnDays", 7),
                cod=p.get("cod", True),
                tint=p.get("tint", "sand"),
                variants=[
                    VariantIn(
                        sku=f"{p['slug'][:60]}-{v['id']}",
                        name=v["label"],
                        swatch=v.get("swatch"),
                        price_poisha=bdt_to_poisha(base_price),
                        compare_at_price_poisha=bdt_to_poisha(compare) if compare else None,
                        stock=stock,
                        weight_grams=300,
                    )
                    for v in variants
                ],
                attributes=[
                    AttributeOut(name=s["label"], value=s["value"]) for s in p.get("specs") or []
                ],
            ),
            status="active",
        )
        await catalog.update_product(
            product_id,
            sold_count=(flash["sold"] if flash else p["reviewCount"] * 3),
            created_at=datetime.fromisoformat(p["createdAt"].replace("Z", "+00:00")),
        )
        for order, image in enumerate(p.get("images") or []):
            await catalog.add_image(
                product_id, key_of(image) or "", alt=p["title"], sort_order=order
            )
        variant_ids = await catalog.variant_ids_for_product(product_id)
        first_variant[p["slug"]] = variant_ids[0]
        created += 1

    # the running flash sale
    items = []
    for p in data["products"]:
        flash = p.get("flash")
        variant_id = first_variant.get(p["slug"])
        if flash and variant_id:
            items.append(
                (
                    variant_id,
                    bdt_to_poisha(p["price"]),
                    flash["sold"] + flash["left"],
                    flash["sold"],
                )
            )
    if items:
        await promotions.upsert_flash_sale(FLASH_TITLE, timedelta(days=FLASH_DAYS), items)

    # the sample voucher the storefront mentions (demo data: Tk 100 off, once per person)
    if await promotions.get_coupon("FREYA100") is None:
        await promotions.create_coupon(
            "FREYA100", "fixed", bdt_to_poisha(100), min_order_poisha=bdt_to_poisha(500)
        )

    # home page and footer pages
    await content.replace_banners(
        "home_hero",
        [
            {
                "title": f"{b['headline']} {b['accent']}",
                "subtitle": b["copy"],
                "link": b["primaryCta"]["href"],
                "image_key": key_of(b.get("image")),
                "extra": {
                    "pill": b["pill"],
                    "headline": b["headline"],
                    "accent": b["accent"],
                    "copy": b["copy"],
                    "primary_cta": b["primaryCta"],
                    "secondary_cta": b.get("secondaryCta"),
                },
            }
            for b in data["banners"]
        ],
    )
    await content.replace_banners("home_strip", [])
    await content.replace_home_sections(
        [
            {"type": "best_sellers", "title": "Best sellers", "config": {"limit": 12}},
            {"type": "new_arrivals", "title": "New arrivals", "config": {"limit": 12}},
            {
                "type": "category",
                "title": "Electronics",
                "config": {"limit": 8, "category": "electronics"},
            },
        ]
    )
    await load_pages(content, data["pages"])

    await delete_prefix("catalog:")
    await delete_prefix("content:")
    return {
        "sellers": len(seller_ids),
        "categories": len(category_ids) + len(sub_ids),
        "products_created": created,
        "products_skipped": skipped,
        "flash_items": len(items),
        "pages": len(data["pages"]),
    }


async def _main(pages_only: bool = False) -> None:
    load_all_models()
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            if pages_only:
                count = await run_pages(session)
                await session.commit()
                print(f"Wrote {count} footer pages. Nothing else was touched.")
                return
            summary = await run(session)
            await session.commit()
    finally:
        await engine.dispose()
    print("Seeded:", ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in summary.items()))
    print(f"The flash sale ends in {FLASH_DAYS} days; run this again to extend it.")
    print(
        "Search: with SEARCH_PROVIDER=fake the index fills itself on the first search; with meili run the reindex task."
    )


def main() -> None:
    asyncio.run(_main(pages_only="--pages-only" in sys.argv[1:]))


if __name__ == "__main__":
    main()
