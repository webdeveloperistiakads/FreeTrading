"""Business rules for content; the only place other modules may call.

Phase: 3

Also puts the home page together from the catalog and promotions in one answer.
"""

from datetime import UTC, datetime
from typing import Any

from app.core.cache import remember
from app.core.company import fill, get_company
from app.core.config import get_settings
from app.core.storage_urls import public_url
from app.integrations.payments import available_methods
from app.modules.catalog.service import CatalogService
from app.modules.content.exceptions import PageNotFound
from app.modules.content.models import Banner, HomeSection
from app.modules.content.repository import ContentRepository
from app.modules.content.schemas import (
    BannerOut,
    FlashSaleCurrent,
    HomeOut,
    HomeSectionOut,
    PageOut,
    SiteInfoOut,
)
from app.modules.promotions.service import PromotionsService
from app.modules.shipping.service import ShippingService

CACHE_TTL = 60
CACHE_PREFIX = "content:"
# Published after an admin changes a page, banner or section.
CONTENT_CHANGED = "content_changed"


def _banner(b: Banner) -> BannerOut:
    return BannerOut(
        id=b.id,
        placement=b.placement,
        title=b.title,
        subtitle=b.subtitle,
        link=b.link,
        image_url=public_url(b.image_key),
        extra=b.extra,
        sort_order=b.sort_order,
    )


class ContentService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: ContentRepository,
        catalog: CatalogService,
        promotions: PromotionsService,
        shipping: ShippingService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.promotions = promotions
        self.shipping = shipping

    async def get_page(self, slug: str) -> PageOut:
        async def build() -> PageOut:
            page = await self.repo.get_page(slug)
            if page is None:
                raise PageNotFound(slug)
            # company details are put in when the page is read, never stored in it
            return PageOut(
                slug=page.slug,
                title=fill(page.title),
                body=fill(page.body),
                updated_at=page.updated_at,
            )

        return await remember(f"{CACHE_PREFIX}page:{slug}", CACHE_TTL, build, PageOut)

    async def site_info(self) -> SiteInfoOut:
        company = get_company()
        inside, outside = await self.shipping.preview_fees()
        return SiteInfoOut(
            name=company.name,
            legal_name=company.COMPANY_LEGAL_NAME,
            address=company.COMPANY_ADDRESS,
            hotline=company.COMPANY_HOTLINE,
            whatsapp=company.COMPANY_WHATSAPP,
            support_email=company.COMPANY_SUPPORT_EMAIL,
            seller_email=company.COMPANY_SELLER_EMAIL,
            privacy_email=company.COMPANY_PRIVACY_EMAIL,
            dbid=company.COMPANY_DBID,
            trade_licence=company.COMPANY_TRADE_LICENCE,
            tin=company.COMPANY_TIN,
            bin=company.COMPANY_BIN if company.VAT_ENABLED else "",
            vat_enabled=company.VAT_ENABLED,
            vat_rate_bps=company.VAT_RATE_BPS,
            website=get_settings().site_domain,
            commission_rate_bps=get_settings().COMMISSION_RATE_BPS,
            plans_enabled=get_settings().PLANS_ENABLED,
            delivery_inside_poisha=inside,
            delivery_outside_poisha=outside,
            online_payment_methods=available_methods(),
        )

    async def current_flash_sale(self) -> FlashSaleCurrent | None:
        sale = await self.promotions.current_flash_sale()
        if sale is None:
            return None
        products = await self.catalog.cards_for_variants([i.variant_id for i in sale.items])
        discounts = [
            round((p.price_poisha - p.flash.sale_price_poisha) * 100 / p.price_poisha)
            for p in products
            if p.flash and p.price_poisha > 0
        ]
        return FlashSaleCurrent(
            id=sale.id,
            title=sale.title,
            starts_at=sale.starts_at,
            ends_at=sale.ends_at,
            up_to_percent=max(discounts, default=0),
            products=products,
        )

    async def home(self) -> HomeOut:
        async def build() -> HomeOut:
            now = datetime.now(UTC)
            sections = []
            for s in await self.repo.sections():
                limit = int(s.config.get("limit", 12))
                if s.type == "best_sellers":
                    products = await self.catalog.top_products("popular", limit)
                elif s.type == "new_arrivals":
                    products = await self.catalog.top_products("newest", limit)
                elif s.type == "category":
                    products = await self.catalog.top_products(
                        "popular", limit, str(s.config.get("category"))
                    )
                else:
                    continue
                sections.append(
                    HomeSectionOut(id=s.id, type=s.type, title=s.title, products=products)
                )
            return HomeOut(
                hero_banners=[_banner(b) for b in await self.repo.banners("home_hero", now)],
                strip_banners=[_banner(b) for b in await self.repo.banners("home_strip", now)],
                flash_sale=await self.current_flash_sale(),
                categories=await self.catalog.category_tree(),
                sections=sections,
            )

        return await remember(f"{CACHE_PREFIX}home", CACHE_TTL, build, HomeOut)

    # ---- writes (seed script now, admin screens in Phase 6)
    async def upsert_page(self, slug: str, title: str, body: dict[str, Any]) -> None:
        await self.repo.upsert_page(slug, title, body)

    async def replace_banners(self, placement: str, items: list[dict[str, Any]]) -> None:
        await self.repo.replace_banners(
            placement,
            [
                Banner(
                    placement=placement,
                    title=i["title"],
                    subtitle=i.get("subtitle"),
                    link=i.get("link"),
                    image_key=i.get("image_key"),
                    extra=i.get("extra", {}),
                    sort_order=n,
                )
                for n, i in enumerate(items)
            ],
        )

    async def replace_home_sections(self, items: list[dict[str, Any]]) -> None:
        await self.repo.replace_sections(
            [
                HomeSection(
                    type=i["type"], title=i["title"], config=i.get("config", {}), sort_order=n
                )
                for n, i in enumerate(items)
            ]
        )
