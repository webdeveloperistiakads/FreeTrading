"""Business rules for catalog; the only place other modules may call.

Phase: 3

Public reads are cached in Redis for 60 seconds under the prefix "catalog:". The cache is cleared
whenever a "product_changed" event arrives (see events.py).
"""

import hashlib
import re
import uuid
from typing import Any

import nh3

from app.core import events
from app.core.cache import remember
from app.core.config import get_settings
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.storage_urls import public_url
from app.integrations.storage import get_storage
from app.modules.catalog.exceptions import (
    CategoryNotFound,
    DuplicateSku,
    InvalidStatusChange,
    OutOfStock,
    ProductNotFound,
    RejectionReasonRequired,
    UploadNotFound,
)
from app.modules.catalog.images import process_image
from app.modules.catalog.models import Product, ProductImage, ProductVariant, StockMovement
from app.modules.catalog.repository import CatalogRepository, ProductFilters, sort_value
from app.modules.catalog.schemas import (
    AttributeOut,
    BrandOut,
    CategoryDetailOut,
    CategoryFilters,
    CategoryOut,
    Crumb,
    DeliveryEstimate,
    DeliveryEstimates,
    FlashInfo,
    ImageOut,
    PriceRange,
    ProductCard,
    ProductDetail,
    ProductIn,
    ProductRef,
    ProductSort,
    SellableVariant,
    UploadConfirmOut,
    UploadUrlOut,
    VariantOut,
)
from app.modules.promotions.schemas import FlashPrice
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.service import SellersService
from app.modules.shipping.exceptions import UnknownDeliveryZone
from app.modules.shipping.service import INSIDE_DHAKA, OUTSIDE_DHAKA, ShippingService

CACHE_TTL = 60
CACHE_PREFIX = "catalog:"
PRODUCT_CHANGED = "product_changed"
IMAGE_UPLOADED = "catalog.image_uploaded"
ETA_INSIDE = "1 to 2 days"
ETA_OUTSIDE = "3 to 5 days"
RATING_STEPS = [4, 3, 2, 1]

ALLOWED_TAGS = {"p", "br", "ul", "ol", "li", "strong", "b", "em", "i", "h3", "h4", "a", "span"}
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}

STATUS_FLOW: dict[str, set[str]] = {
    "draft": {"pending_review", "archived"},
    "pending_review": {"active", "rejected", "draft"},
    "active": {"archived", "pending_review"},
    "rejected": {"draft", "pending_review", "archived"},
    "archived": {"active", "draft"},
}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def sanitize_html(html: str) -> str:
    """Keep simple formatting, drop scripts, styles, event handlers and unsafe links."""
    return nh3.clean(
        html,
        tags=ALLOWED_TAGS,
        attributes={"a": {"href"}},
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )


def sized_key(key: str, width: int) -> str:
    """images/abc-800.webp -> images/abc-320.webp. Keys that are not sized uploads stay as they are."""
    return re.sub(r"-800\.webp$", f"-{width}.webp", key)


class CatalogService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: CatalogRepository,
        sellers: SellersService,
        promotions: PromotionsService,
        shipping: ShippingService,
    ) -> None:
        self.repo = repo
        self.sellers = sellers
        self.promotions = promotions
        self.shipping = shipping

    # ------------------------------------------------------------------ categories and brands
    async def category_tree(self) -> list[CategoryOut]:
        async def build() -> list[CategoryOut]:
            categories = await self.repo.all_categories()
            counts = await self.repo.product_counts_by_category(
                await self.sellers.inactive_seller_ids()
            )
            nodes = {
                c.id: CategoryOut(
                    id=c.id,
                    parent_id=c.parent_id,
                    name=c.name,
                    slug=c.slug,
                    icon_key=c.icon_key,
                    image_url=public_url(c.image_key),
                    tint=c.tint,
                    show_in_nav=c.show_in_nav,
                    sort_order=c.sort_order,
                    product_count=counts.get(c.id, 0),
                )
                for c in categories
            }
            roots: list[CategoryOut] = []
            for node in nodes.values():
                parent = nodes.get(node.parent_id) if node.parent_id else None
                if parent is None:
                    roots.append(node)
                else:
                    parent.children.append(node)
                    parent.product_count += node.product_count
            return roots

        return await remember(f"{CACHE_PREFIX}categories", CACHE_TTL, build, list[CategoryOut])

    async def _category_ids_under(self, slug: str) -> list[uuid.UUID]:
        """The category and all its children."""
        for root in await self.category_tree():
            stack = [root]
            while stack:
                node = stack.pop()
                if node.slug == slug:
                    ids: list[uuid.UUID] = []
                    walk = [node]
                    while walk:
                        current = walk.pop()
                        ids.append(current.id)
                        walk.extend(current.children)
                    return ids
                stack.extend(node.children)
        raise CategoryNotFound(slug)

    async def category_detail(self, slug: str) -> CategoryDetailOut:
        async def build() -> CategoryDetailOut:
            category = await self.repo.get_category_by_slug(slug)
            if category is None:
                raise CategoryNotFound(slug)
            ids = await self._category_ids_under(slug)
            excluded = await self.sellers.inactive_seller_ids()
            filters = ProductFilters(category_ids=ids, exclude_seller_ids=excluded)
            low, high = await self.repo.price_range(filters)
            brands = [
                BrandOut(
                    id=b.id,
                    name=b.name,
                    slug=b.slug,
                    logo_url=public_url(b.logo_key),
                    product_count=n,
                )
                for b, n in await self.repo.brand_counts(ids, excluded)
            ]
            tree = await self.category_tree()
            node = self._find(tree, slug)
            assert node is not None  # noqa: S101
            crumbs: list[Crumb] = []
            current: Any = category
            while current is not None:
                crumbs.insert(0, Crumb(name=current.name, slug=current.slug))
                current = (
                    (await self.repo.categories_by_ids([current.parent_id]))[0]
                    if current.parent_id
                    else None
                )
            return CategoryDetailOut(
                category=node,
                breadcrumbs=crumbs,
                filters=CategoryFilters(
                    price_range=PriceRange(min_poisha=low, max_poisha=high),
                    brands=brands,
                    ratings=RATING_STEPS,
                ),
            )

        return await remember(f"{CACHE_PREFIX}category:{slug}", CACHE_TTL, build, CategoryDetailOut)

    @staticmethod
    def _find(nodes: list[CategoryOut], slug: str) -> CategoryOut | None:
        for node in nodes:
            if node.slug == slug:
                return node
            found = CatalogService._find(node.children, slug)
            if found:
                return found
        return None

    async def list_brands(self) -> list[BrandOut]:
        async def build() -> list[BrandOut]:
            counts = {
                b.id: n
                for b, n in await self.repo.brand_counts(
                    None, await self.sellers.inactive_seller_ids()
                )
            }
            return [
                BrandOut(
                    id=b.id,
                    name=b.name,
                    slug=b.slug,
                    logo_url=public_url(b.logo_key),
                    product_count=counts.get(b.id, 0),
                )
                for b in await self.repo.all_brands()
            ]

        return await remember(f"{CACHE_PREFIX}brands", CACHE_TTL, build, list[BrandOut])

    async def suggest_taxonomy(self, text: str) -> tuple[list[CategoryOut], list[BrandOut]]:
        """Categories and brands whose name contains the text (for search suggestions)."""
        tree = await self.category_tree()
        cats = []
        for c in await self.repo.match_categories(text, 3):
            node = self._find(tree, c.slug)
            if node:
                cats.append(node)
        brands = [
            BrandOut(id=b.id, name=b.name, slug=b.slug, logo_url=public_url(b.logo_key))
            for b in await self.repo.match_brands(text, 3)
        ]
        return cats, brands

    # ------------------------------------------------------------------ building cards
    async def _cards(self, products: list[Product]) -> list[ProductCard]:
        if not products:
            return []
        ids = [p.id for p in products]
        categories = {c.id: c for c in await self.repo.all_categories(only_active=False)}
        sellers = await self.sellers.get_summaries(list({p.seller_id for p in products}))
        brands = {
            b.id: b
            for b in await self.repo.brands_by_ids([p.brand_id for p in products if p.brand_id])
        }
        variants_by_product: dict[uuid.UUID, list[ProductVariant]] = {}
        for v in await self.repo.variants_for(ids):
            variants_by_product.setdefault(v.product_id, []).append(v)
        images_by_product: dict[uuid.UUID, list[ProductImage]] = {}
        for img in await self.repo.images_for(ids):
            images_by_product.setdefault(img.product_id, []).append(img)
        flash = await self.promotions.flash_prices(
            [v.id for vs in variants_by_product.values() for v in vs]
        )

        cards = []
        for p in products:
            category = categories.get(p.category_id)
            parent = categories.get(category.parent_id) if category and category.parent_id else None
            top = parent or category
            seller = sellers.get(p.seller_id)
            variants = variants_by_product.get(p.id, [])
            imgs = [
                public_url(i.key) or ""
                for i in images_by_product.get(p.id, [])
                if i.variant_id is None
            ]
            compare = (
                p.compare_at_price_poisha
                if p.compare_at_price_poisha and p.compare_at_price_poisha > p.min_price_poisha
                else None
            )
            cards.append(
                ProductCard(
                    id=p.id,
                    slug=p.slug,
                    name=p.name,
                    category_slug=top.slug if top else "",
                    category_name=top.name if top else "",
                    subcategory=category.name if parent and category else None,
                    seller_slug=seller.slug if seller else "",
                    seller_name=seller.name if seller else "",
                    brand=brands[p.brand_id].name if p.brand_id in brands else None,
                    price_poisha=p.min_price_poisha,
                    price_display=format_tk(p.min_price_poisha),
                    compare_at_price_poisha=compare,
                    compare_at_display=format_tk(compare) if compare else None,
                    discount_percent=round((compare - p.min_price_poisha) * 100 / compare)
                    if compare
                    else 0,
                    rating_avg=float(p.rating_avg),
                    rating_count=p.rating_count,
                    sold_count=p.sold_count,
                    return_days=p.return_days,
                    cod=p.cod,
                    tint=p.tint,
                    is_medicine=p.is_medicine,
                    needs_prescription=p.needs_prescription,
                    in_stock=any(v.stock - v.reserved > 0 for v in variants),
                    default_variant_id=next(
                        (v.id for v in variants if v.stock - v.reserved > 0),
                        variants[0].id if variants else None,
                    ),
                    image_url=imgs[0] if imgs else None,
                    image_urls=imgs[:3],
                    flash=self._flash_info(
                        next((flash[v.id] for v in variants if v.id in flash), None)
                    ),
                    created_at=p.created_at,
                )
            )
        return cards

    @staticmethod
    def _flash_info(price: FlashPrice | None) -> FlashInfo | None:
        if price is None:
            return None
        return FlashInfo(
            sale_price_poisha=price.sale_price_poisha,
            sale_price_display=format_tk(price.sale_price_poisha),
            sold=price.sold,
            left=price.left,
            max_per_order=price.per_user_limit,
        )

    async def cards_by_ids(self, ids: list[uuid.UUID]) -> list[ProductCard]:
        """Public products with these ids, in the order asked for."""
        if not ids:
            return []
        excluded = await self.sellers.inactive_seller_ids()
        rows = await self.repo.list_products(
            ProductFilters(ids=ids, exclude_seller_ids=excluded), "popular", None, len(ids)
        )
        by_id = {c.id: c for c in await self._cards(rows)}
        return [by_id[i] for i in ids if i in by_id]

    async def cards_for_variants(self, variant_ids: list[uuid.UUID]) -> list[ProductCard]:
        """One card per product that owns these variants, in the order of the first variant seen."""
        order: list[uuid.UUID] = []
        by_variant = {v.id: v.product_id for v in await self.repo.variants_by_ids(variant_ids)}
        for vid in variant_ids:
            pid = by_variant.get(vid)
            if pid and pid not in order:
                order.append(pid)
        return await self.cards_by_ids(order)

    # ------------------------------------------------------------------ product lists and pages
    async def list_products(
        self,
        *,
        category: str | None = None,
        brand: str | None = None,
        min_price_poisha: int | None = None,
        max_price_poisha: int | None = None,
        rating: float | None = None,
        seller_slug: str | None = None,
        is_medicine: bool | None = None,
        ids: list[uuid.UUID] | None = None,
        sort: ProductSort = "popular",
        cursor: str | None = None,
        limit: int = 20,
    ) -> CursorPage[ProductCard]:
        key = hashlib.sha256(
            repr(
                (
                    category,
                    brand,
                    min_price_poisha,
                    max_price_poisha,
                    rating,
                    seller_slug,
                    is_medicine,
                    ids,
                    sort,
                    cursor,
                    limit,
                )
            ).encode()
        ).hexdigest()

        async def build() -> CursorPage[ProductCard]:
            filters = ProductFilters(
                category_ids=await self._category_ids_under(category) if category else None,
                brand_slug=brand,
                min_price_poisha=min_price_poisha,
                max_price_poisha=max_price_poisha,
                min_rating=rating,
                is_medicine=is_medicine,
                ids=ids,
                exclude_seller_ids=await self.sellers.inactive_seller_ids(),
            )
            if seller_slug:
                seller_id = await self.sellers.id_for_slug(seller_slug)
                if seller_id is None:
                    return CursorPage(items=[])
                filters.seller_id = seller_id
            after = decode_keyset(cursor) if cursor else None
            rows = await self.repo.list_products(filters, sort, after, limit + 1)
            page, more = rows[:limit], len(rows) > limit
            cards = await self._cards(page)
            next_cursor = (
                encode_keyset(sort_value(page[-1], sort), str(page[-1].id)) if more else None
            )
            return CursorPage(items=cards, next_cursor=next_cursor)

        return await remember(
            f"{CACHE_PREFIX}products:{key}", CACHE_TTL, build, CursorPage[ProductCard]
        )

    async def top_products(
        self, sort: ProductSort, limit: int, category: str | None = None
    ) -> list[ProductCard]:
        """For home sections: best sellers, new arrivals, or the best of one category."""
        return (
            await self.list_products(category=category, sort=sort, limit=limit, is_medicine=False)
        ).items

    async def get_product(self, slug: str) -> ProductDetail:
        async def build() -> ProductDetail:
            excluded = await self.sellers.inactive_seller_ids()
            product = await self.repo.get_public_by_slug(slug, excluded)
            if product is None:
                raise ProductNotFound(slug)
            return await self._detail(product)

        return await remember(f"{CACHE_PREFIX}product:{slug}", CACHE_TTL, build, ProductDetail)

    async def _detail(self, product: Product) -> ProductDetail:
        card = (await self._cards([product]))[0]
        variants = await self.repo.variants_for([product.id])
        images = await self.repo.images_for([product.id])
        attributes = await self.repo.attributes_for(product.id)
        flash = await self.promotions.flash_prices([v.id for v in variants])
        seller = await self.sellers.get_summary(product.seller_id)
        assert seller is not None  # noqa: S101
        image_for_variant = {i.variant_id: public_url(i.key) for i in images if i.variant_id}
        return ProductDetail(
            **card.model_dump(),
            description_html=product.description,
            about=[
                re.sub(r"<[^>]+>", "", m).strip()
                for m in re.findall(r"<li>(.*?)</li>", product.description, re.S)
            ],
            variants=[
                VariantOut(
                    id=v.id,
                    sku=v.sku,
                    name=v.name,
                    swatch=v.swatch,
                    price_poisha=v.price_poisha,
                    price_display=format_tk(v.price_poisha),
                    compare_at_price_poisha=v.compare_at_price_poisha,
                    compare_at_display=format_tk(v.compare_at_price_poisha)
                    if v.compare_at_price_poisha
                    else None,
                    stock_available=max(0, v.stock - v.reserved),
                    in_stock=v.stock - v.reserved > 0,
                    weight_grams=v.weight_grams,
                    image_url=image_for_variant.get(v.id),
                    flash=self._flash_info(flash.get(v.id)),
                )
                for v in variants
            ],
            images=[
                ImageOut(
                    id=i.id,
                    variant_id=i.variant_id,
                    url=public_url(i.key) or "",
                    thumb_url=public_url(sized_key(i.key, 320)) or "",
                    large_url=public_url(sized_key(i.key, 1600)) or "",
                    alt=i.alt or product.name,
                    width=i.width,
                    height=i.height,
                )
                for i in images
            ],
            attributes=[AttributeOut(name=a.name, value=a.value) for a in attributes],
            seller=seller,
            delivery=await self._delivery(),
        )

    async def _delivery(self) -> DeliveryEstimates:
        settings = get_settings()

        async def fee(zone: str, fallback: int) -> int:
            try:
                return await self.shipping.fee_poisha(zone)
            except UnknownDeliveryZone:
                return fallback

        inside = await fee(INSIDE_DHAKA, settings.INSIDE_DHAKA_FEE_POISHA)
        outside = await fee(OUTSIDE_DHAKA, settings.OUTSIDE_DHAKA_FEE_POISHA)
        return DeliveryEstimates(
            inside_dhaka=DeliveryEstimate(
                fee_poisha=inside, fee_display=format_tk(inside), eta=ETA_INSIDE
            ),
            outside_dhaka=DeliveryEstimate(
                fee_poisha=outside, fee_display=format_tk(outside), eta=ETA_OUTSIDE
            ),
        )

    async def related_products(self, product_id: uuid.UUID, limit: int = 8) -> list[ProductCard]:
        async def build() -> list[ProductCard]:
            excluded = await self.sellers.inactive_seller_ids()
            product = await self.repo.get_public_by_id(product_id, excluded)
            if product is None:
                raise ProductNotFound(product_id)
            return await self._cards(await self.repo.related(product, excluded, limit))

        return await remember(
            f"{CACHE_PREFIX}related:{product_id}:{limit}", CACHE_TTL, build, list[ProductCard]
        )

    # ------------------------------------------------------------------ writes (used by seed, sellers and admin)
    async def _changed(self, product_id: uuid.UUID) -> None:
        await events.publish(PRODUCT_CHANGED, {"product_id": str(product_id)})

    async def create_product(self, data: ProductIn, *, status: str = "draft") -> uuid.UUID:
        slug = data.slug or slugify(data.name)
        for sku in (v.sku for v in data.variants):
            if await self.repo.get_variant_by_sku(sku):
                raise DuplicateSku(sku)
        product = await self.repo.add_product(
            Product(
                seller_id=data.seller_id,
                category_id=data.category_id,
                brand_id=data.brand_id,
                name=data.name,
                slug=slug,
                description=sanitize_html(data.description),
                status=status,
                is_medicine=data.is_medicine,
                needs_prescription=data.needs_prescription,
                return_days=data.return_days,
                cod=data.cod,
                tint=data.tint,
            )
        )
        for order, v in enumerate(data.variants):
            await self.repo.add_variant(
                ProductVariant(
                    product_id=product.id,
                    sku=v.sku,
                    name=v.name,
                    swatch=v.swatch,
                    price_poisha=v.price_poisha,
                    compare_at_price_poisha=v.compare_at_price_poisha,
                    stock=v.stock,
                    weight_grams=v.weight_grams,
                    sort_order=order,
                )
            )
        await self.repo.replace_attributes(product.id, [(a.name, a.value) for a in data.attributes])
        await self.repo.refresh_price_summary(product.id)
        await self._changed(product.id)
        return product.id

    async def update_product(self, product_id: uuid.UUID, **changes: Any) -> None:
        """Change name, description, tint, return_days, cod or brand_id."""
        product = await self.repo.get_by_id(product_id)
        if product is None:
            raise ProductNotFound(product_id)
        for key in (
            "name",
            "tint",
            "return_days",
            "cod",
            "brand_id",
            "rating_avg",
            "rating_count",
            "sold_count",
            "created_at",
        ):
            if key in changes:
                setattr(product, key, changes[key])
        if "description" in changes:
            product.description = sanitize_html(changes["description"])
        await self.repo.session.flush()
        await self._changed(product_id)

    async def upsert_category(self, slug: str, **values: Any) -> uuid.UUID:
        """Create or update a category by slug (seed script now, admin screens in Phase 6)."""
        row = await self.repo.upsert_category(slug, values)
        await events.publish(
            PRODUCT_CHANGED, {"product_id": ""}
        )  # forget the cached category pages
        return row.id

    async def upsert_brand(self, slug: str, name: str, logo_key: str | None = None) -> uuid.UUID:
        return (await self.repo.upsert_brand(slug, name, logo_key)).id

    async def variant_prices(self, variant_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        return {v.id: v.price_poisha for v in await self.repo.variants_by_ids(variant_ids)}

    async def top_category_names(self, variant_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        """For reports: the top level category of each variant's product."""
        by_variant = await self.repo.variant_category_ids(variant_ids)
        categories = {c.id: c for c in await self.repo.all_categories(only_active=False)}

        def top(category_id: uuid.UUID) -> str:
            row = categories[category_id]
            seen = {row.id}
            while row.parent_id in categories and row.parent_id not in seen:
                row = categories[row.parent_id]
                seen.add(row.id)
            return row.name

        return {v: top(c) for v, c in by_variant.items() if c in categories}

    async def product_id_for_slug(self, slug: str) -> uuid.UUID | None:
        row = await self.repo.get_product_by_slug_any(slug)
        return row.id if row else None

    async def variant_ids_for_product(self, product_id: uuid.UUID) -> list[uuid.UUID]:
        return [v.id for v in await self.repo.variants_for([product_id], only_active=False)]

    @staticmethod
    def refuse_move(current: str, wanted: str) -> None:
        raise InvalidStatusChange(current, wanted)

    async def set_status(
        self, product_id: uuid.UUID, status: str, reason: str | None = None
    ) -> None:
        product = await self.repo.get_by_id(product_id)
        if product is None:
            raise ProductNotFound(product_id)
        if status not in STATUS_FLOW.get(product.status, set()):
            raise InvalidStatusChange(product.status, status)
        if status == "rejected" and not (reason and reason.strip()):
            raise RejectionReasonRequired
        product.status = status
        product.rejection_reason = reason.strip() if status == "rejected" and reason else None
        await self.repo.session.flush()
        await self._changed(product_id)

    async def soft_delete(self, product_id: uuid.UUID) -> None:
        from datetime import UTC, datetime

        product = await self.repo.get_by_id(product_id)
        if product is None:
            raise ProductNotFound(product_id)
        product.deleted_at = datetime.now(UTC)
        await self.repo.session.flush()
        await self._changed(product_id)

    async def adjust_stock(
        self,
        variant_id: uuid.UUID,
        change: int,
        reason: str,
        *,
        actor_id: uuid.UUID | None = None,
        reference_id: uuid.UUID | None = None,
    ) -> int:
        """Add or take stock (reasons manual, restock, order_returned). Returns the new stock.

        The row is locked (SELECT ... FOR UPDATE) so two changes at the same moment cannot lose one.
        Orders reserve stock in Phase 4 with their own reasons.
        """
        if reason not in ("manual", "restock", "order_returned"):
            raise ValueError(f"adjust_stock does not handle the reason {reason!r}")
        variant = await self.repo.lock_variant(variant_id)
        if variant is None:
            raise ProductNotFound(variant_id)
        available = variant.stock - variant.reserved
        if change < 0 and -change > available:
            raise OutOfStock(max(0, available))
        variant.stock += change
        await self.repo.add_stock_movement(
            StockMovement(
                variant_id=variant_id,
                change=change,
                reason=reason,
                actor_id=actor_id,
                reference_id=reference_id,
            )
        )
        await self._changed(variant.product_id)
        return variant.stock

    # ------------------------------------------------------------------ selling (cart, orders)
    async def sellable_variants(
        self, variant_ids: list[uuid.UUID], *, lock: bool = False
    ) -> dict[uuid.UUID, SellableVariant]:
        """Name, price, stock and whether it can be bought, for these variants. Unknown ids are
        left out. lock=True takes the row locks (in id order) before reading the stock."""
        read = self.repo.lock_variants if lock else self.repo.variants_by_ids
        variants = await read(variant_ids)
        products = {
            p.id: p
            for p in await self.repo.products_by_ids_any(list({v.product_id for v in variants}))
        }
        images: dict[uuid.UUID, list[ProductImage]] = {}
        for image in await self.repo.images_for(list(products)):
            images.setdefault(image.product_id, []).append(image)
        inactive_shops = set(await self.sellers.inactive_seller_ids())
        out: dict[uuid.UUID, SellableVariant] = {}
        for v in variants:
            p = products[v.product_id]
            pictures = images.get(p.id, [])
            picture = next(
                (i for i in pictures if i.variant_id == v.id),
                next((i for i in pictures if i.variant_id is None), None),
            )
            out[v.id] = SellableVariant(
                variant_id=v.id,
                product_id=p.id,
                seller_id=p.seller_id,
                product_name=p.name,
                product_slug=p.slug,
                variant_name=v.name,
                sku=v.sku,
                image_key=picture.key if picture else None,
                image_url=public_url(picture.key) if picture else None,
                price_poisha=v.price_poisha,
                compare_at_price_poisha=v.compare_at_price_poisha,
                available=max(0, v.stock - v.reserved),
                active=v.is_active
                and p.status == "active"
                and p.deleted_at is None
                and p.seller_id not in inactive_shops,
                needs_prescription=p.needs_prescription,
                return_days=p.return_days,
            )
        return out

    async def product_changed(self, product_id: uuid.UUID) -> None:
        """Forget cached pages and update search, after the commit."""
        await self._changed(product_id)

    @staticmethod
    def low_stock_threshold() -> int:
        return get_settings().LOW_STOCK_THRESHOLD

    async def variant_weights(self, variant_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        return {v.id: v.weight_grams for v in await self.repo.variants_by_ids(variant_ids)}

    async def low_stock_count(self, seller_id: uuid.UUID) -> int:
        return await self.repo.low_stock_count(seller_id, get_settings().LOW_STOCK_THRESHOLD)

    async def short_of_stock(self, wanted: dict[uuid.UUID, int]) -> bool:
        """True when some variant has fewer free pieces than wanted, read without a lock. A
        sold out order is then refused without waiting in line for the row; an order that passes
        is checked again under the lock."""
        free = await self.repo.available(list(wanted))
        return any(free.get(variant, 0) < qty for variant, qty in wanted.items())

    async def reserve_stock(
        self,
        variant_id: uuid.UUID,
        qty: int,
        *,
        reference_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
    ) -> None:
        """Hold stock for an order (reserved += qty). Raises OutOfStock."""
        variant = await self.repo.lock_variant(variant_id)
        if variant is None:
            raise ProductNotFound(variant_id)
        available = variant.stock - variant.reserved
        if qty > available:
            raise OutOfStock(max(0, available))
        variant.reserved += qty
        await self._movement(variant, -qty, "order_reserved", reference_id, actor_id)

    async def release_stock(
        self,
        lines: list[tuple[uuid.UUID, int]],
        reason: str,
        *,
        reference_id: uuid.UUID,
        actor_id: uuid.UUID | None = None,
    ) -> None:
        """Give held stock back: order_cancelled, or order_returned (the parcel came back)."""
        if reason not in ("order_cancelled", "order_returned"):
            raise ValueError(f"release_stock does not handle the reason {reason!r}")
        wanted: dict[uuid.UUID, int] = {}
        for variant_id, qty in lines:
            wanted[variant_id] = wanted.get(variant_id, 0) + qty
        for variant in await self.repo.lock_variants(list(wanted)):
            qty = wanted[variant.id]
            variant.reserved = max(0, variant.reserved - qty)
            await self._movement(variant, qty, reason, reference_id, actor_id)

    async def consume_stock(self, lines: list[tuple[uuid.UUID, int]]) -> None:
        """Delivered: the held units leave the shelf (stock and reserved both go down) and count
        as sold. No stock movement: the reservation already recorded it."""
        wanted: dict[uuid.UUID, int] = {}
        for variant_id, qty in lines:
            wanted[variant_id] = wanted.get(variant_id, 0) + qty
        for variant in await self.repo.lock_variants(list(wanted)):
            qty = wanted[variant.id]
            variant.stock = max(0, variant.stock - qty)
            variant.reserved = max(0, variant.reserved - qty)
            await self.repo.session.flush()
            await self.repo.add_sold(variant.product_id, qty)
            await self._changed(variant.product_id)

    async def restock_returned(
        self,
        lines: list[tuple[uuid.UUID, int]],
        *,
        reference_id: uuid.UUID,
        actor_id: uuid.UUID | None,
    ) -> None:
        """Delivered goods came back: they go on the shelf again (stock up, a stock movement,
        and no longer counted as sold)."""
        wanted: dict[uuid.UUID, int] = {}
        for variant_id, qty in lines:
            wanted[variant_id] = wanted.get(variant_id, 0) + qty
        for variant in await self.repo.lock_variants(list(wanted)):
            qty = wanted[variant.id]
            variant.stock += qty
            await self.repo.session.flush()
            await self.repo.add_sold(variant.product_id, -qty)
            await self._movement(variant, qty, "order_returned", reference_id, actor_id)

    async def product_refs(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, ProductRef]:
        return {
            p.id: ProductRef(id=p.id, seller_id=p.seller_id, name=p.name, slug=p.slug)
            for p in await self.repo.products_by_ids_any(ids)
        }

    async def visible_product(self, product_id: uuid.UUID, *, lock: bool = False) -> ProductRef:
        """A product shoppers can open. lock=True takes its row lock until the commit."""
        excluded = await self.sellers.inactive_seller_ids()
        if lock:
            await self.repo.lock_product(product_id)
        p = await self.repo.get_public_by_id(product_id, excluded)
        if p is None:
            raise ProductNotFound(product_id)
        return ProductRef(id=p.id, seller_id=p.seller_id, name=p.name, slug=p.slug)

    async def set_rating(self, product_id: uuid.UUID, average: float, count: int) -> None:
        """The stars shown for a product. The caller holds the product's row lock."""
        product = await self.repo.lock_product(product_id)
        if product is None:
            return
        product.rating_avg, product.rating_count = round(average, 2), count
        await self.repo.session.flush()
        await self._changed(product_id)

    async def medicine_ids(self, product_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        return {p.id for p in await self.repo.products_by_ids_any(product_ids) if p.is_medicine}

    async def _movement(
        self,
        variant: ProductVariant,
        change: int,
        reason: str,
        reference_id: uuid.UUID,
        actor_id: uuid.UUID | None,
    ) -> None:
        await self.repo.add_stock_movement(
            StockMovement(
                variant_id=variant.id,
                change=change,
                reason=reason,
                reference_id=reference_id,
                actor_id=actor_id,
            )
        )
        await self._changed(variant.product_id)

    async def add_image(
        self,
        product_id: uuid.UUID,
        key: str,
        *,
        alt: str = "",
        variant_id: uuid.UUID | None = None,
        sort_order: int | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> uuid.UUID:
        product = await self.repo.get_by_id(product_id)
        if product is None:
            raise ProductNotFound(product_id)
        if sort_order is None:
            sort_order = len(await self.repo.images_for([product_id]))
        image = await self.repo.add_image(
            ProductImage(
                product_id=product_id,
                variant_id=variant_id,
                key=key,
                alt=alt,
                sort_order=sort_order,
                width=width,
                height=height,
            )
        )
        await self._changed(product_id)
        return image.id

    # ------------------------------------------------------------------ uploads
    async def create_upload_url(
        self, user_id: uuid.UUID, content_type: str, size_bytes: int
    ) -> UploadUrlOut:
        settings = get_settings()
        if size_bytes > settings.UPLOAD_MAX_BYTES:
            from app.modules.catalog.exceptions import InvalidImage

            raise InvalidImage(
                "file_too_large",
                f"The picture is bigger than {settings.UPLOAD_MAX_BYTES // (1024 * 1024)} MB.",
            )
        key = f"uploads/{user_id}/{uuid.uuid4().hex}.{EXTENSIONS[content_type]}"
        url = await get_storage().presign_put(key, content_type, settings.SIGNED_URL_SECONDS)
        return UploadUrlOut(
            upload_url=url,
            key=key,
            headers={"Content-Type": content_type},
            expires_in_seconds=settings.SIGNED_URL_SECONDS,
            max_bytes=settings.UPLOAD_MAX_BYTES,
        )

    async def confirm_upload(
        self,
        user_id: uuid.UUID,
        key: str,
        *,
        product_id: uuid.UUID | None,
        variant_id: uuid.UUID | None,
        alt: str,
    ) -> UploadConfirmOut:
        """The file is in storage: check it is yours and small enough, then queue the picture work."""
        from app.modules.catalog.exceptions import InvalidImage

        if not key.startswith(f"uploads/{user_id}/") or ".." in key:
            raise UploadNotFound
        size = await get_storage().size(key)
        if size is None:
            raise UploadNotFound
        if size > get_settings().UPLOAD_MAX_BYTES:
            await get_storage().delete(key)
            raise InvalidImage("file_too_large", "The picture is bigger than 5 MB.")
        if product_id is not None and await self.repo.get_by_id(product_id) is None:
            raise ProductNotFound(product_id)
        base = f"images/{uuid.uuid4().hex}"
        await events.publish(
            IMAGE_UPLOADED,
            {
                "key": key,
                "base": base,
                "product_id": str(product_id) if product_id else None,
                "variant_id": str(variant_id) if variant_id else None,
                "alt": alt,
            },
        )
        return UploadConfirmOut(key=key, base_key=base, main_key=f"{base}-800.webp")

    async def process_uploaded_image(
        self,
        key: str,
        base: str,
        product_id: uuid.UUID | None,
        variant_id: uuid.UUID | None,
        alt: str,
    ) -> bool:
        """The Celery task's work: check the file, make 320/800/1600 webp, drop metadata, save, attach."""
        storage = get_storage()
        data = await storage.get(key)
        if data is None:
            return False
        try:
            result = process_image(data)
        finally:
            await storage.delete(key)  # the raw upload is never kept
        for width, blob in result.files.items():
            await storage.put(f"{base}-{width}.webp", blob, "image/webp")
        if product_id is not None:
            await self.add_image(
                product_id,
                f"{base}-800.webp",
                alt=alt,
                variant_id=variant_id,
                width=result.width,
                height=result.height,
            )
        return True

    # ------------------------------------------------------------------ search documents
    async def search_document(self, product_id: uuid.UUID) -> dict[str, Any] | None:
        """The search index record of a product, or None when it must not be searchable (not public)."""
        excluded = await self.sellers.inactive_seller_ids()
        product = await self.repo.get_public_by_id(product_id, excluded)
        if product is None:
            return None
        return (await self._documents([product]))[0]

    async def search_documents_page(
        self, after: uuid.UUID | None, limit: int
    ) -> tuple[list[dict[str, Any]], list[uuid.UUID], uuid.UUID | None]:
        """For the full reindex: (documents to add, ids to remove, last id seen). Last id None = finished."""
        excluded = await self.sellers.inactive_seller_ids()
        rows = await self.repo.products_after_id(after, limit)
        if not rows:
            return [], [], None
        public = [
            p
            for p in rows
            if p.status == "active" and p.deleted_at is None and p.seller_id not in excluded
        ]
        gone = [p.id for p in rows if p not in public]
        return await self._documents(public), gone, rows[-1].id

    async def _documents(self, products: list[Product]) -> list[dict[str, Any]]:
        cards = {c.id: c for c in await self._cards(products)}
        categories = {c.id: c for c in await self.repo.all_categories(only_active=False)}
        out = []
        for p in products:
            card = cards[p.id]
            path: list[str] = []
            slugs: list[str] = []
            current = categories.get(p.category_id)
            while current is not None:
                path.insert(0, current.name)
                slugs.insert(0, current.slug)
                current = categories.get(current.parent_id) if current.parent_id else None
            out.append(
                {
                    "id": str(p.id),
                    "slug": p.slug,
                    "name": p.name,
                    "brand": card.brand or "",
                    "category": card.category_slug,
                    "category_name": card.category_name,
                    "subcategory": card.subcategory,
                    "category_path": " > ".join(path),
                    "category_slugs": slugs,
                    "tags": [t for t in (card.subcategory, card.brand, card.seller_name) if t],
                    "price_poisha": p.min_price_poisha,
                    "compare_at_price_poisha": card.compare_at_price_poisha,
                    "rating": float(p.rating_avg),
                    "rating_count": p.rating_count,
                    "sold_count": p.sold_count,
                    "in_stock": card.in_stock,
                    "default_variant_id": str(card.default_variant_id)
                    if card.default_variant_id
                    else None,
                    "is_medicine": p.is_medicine,
                    "needs_prescription": p.needs_prescription,
                    "seller_name": card.seller_name,
                    "seller_slug": card.seller_slug,
                    "image": card.image_url,
                    "images": card.image_urls,
                    "tint": p.tint,
                    "return_days": p.return_days,
                    "cod": p.cod,
                    "created_at": int(p.created_at.timestamp()),
                }
            )
        return out
