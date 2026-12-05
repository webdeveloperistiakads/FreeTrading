"""What a shop may do with its own products and stock. Used only by this module's seller router.

Phase: 5

Every read and write goes through the shop's id inside the query, so another shop's product or
variant is simply "not found". Staff need the "products" permission.

A product on sale goes back to review when what buyers read changes (name, description, category,
brand, prescription flag, details or pictures). Price and stock changes keep it on sale.
"""

import secrets
import uuid
from typing import Any

from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.storage_urls import public_url
from app.modules.catalog.exceptions import (
    BelowReserved,
    CategoryNotFound,
    DuplicateSku,
    ImageNotFound,
    ImageOrderMismatch,
    LastVariant,
    ProductNotFound,
    TooMany,
    VariantNotFound,
)
from app.modules.catalog.models import Product, ProductImage, ProductVariant, StockMovement
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import AttributeOut, ProductIn, VariantIn
from app.modules.catalog.seller_schemas import (
    InventoryItem,
    SellerImageIn,
    SellerImageOut,
    SellerProductIn,
    SellerProductOut,
    SellerProductSummary,
    SellerProductUpdateIn,
    SellerVariantIn,
    SellerVariantOut,
    SellerVariantUpdateIn,
)
from app.modules.catalog.service import CatalogService, sanitize_html, sized_key, slugify
from app.modules.sellers.exceptions import PlanLimitReached
from app.modules.sellers.schemas import SellerContext
from app.modules.sellers.service import SellersService, require_permission

MAX_VARIANTS = 30
MAX_IMAGES = 8
# Changing one of these on a product that is on sale sends it back to review.
REVIEWED_FIELDS = frozenset(
    {"name", "description", "category_id", "brand_id", "needs_prescription", "attributes"}
)


class SellerCatalogService:
    def __init__(
        self, repo: CatalogRepository, catalog: CatalogService, sellers: SellersService
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.sellers = sellers

    # ------------------------------------------------------------------ helpers
    async def _own(self, context: SellerContext, product_id: uuid.UUID) -> Product:
        product = await self.repo.seller_product(context.seller_id, product_id)
        if product is None:
            raise ProductNotFound(product_id)
        return product

    async def _category(self, category_id: uuid.UUID) -> tuple[str, bool]:
        """(name, is a medicine category) of an active category."""
        found = await self.repo.categories_by_ids([category_id])
        if not found or not found[0].is_active:
            raise CategoryNotFound(str(category_id))
        node = found[0]
        name = node.name
        while node.parent_id:
            node = (await self.repo.categories_by_ids([node.parent_id]))[0]
        return name, node.slug == "medicine"

    async def _free_sku(self, sku: str | None, prefix: str) -> str:
        if sku:
            if await self.repo.get_variant_by_sku(sku):
                raise DuplicateSku(sku)
            return sku
        while True:
            made = f"{prefix[:40]}-{secrets.token_hex(4)}"
            if not await self.repo.get_variant_by_sku(made):
                return made

    async def _review_again(self, context: SellerContext, product: Product) -> None:
        if product.status == "active":
            await self.catalog.set_status(
                product.id, "pending_review" if context.shop_status == "active" else "archived"
            )

    # ------------------------------------------------------------------ reading
    @staticmethod
    def _variant_out(v: ProductVariant) -> SellerVariantOut:
        return SellerVariantOut(
            id=v.id,
            sku=v.sku,
            name=v.name,
            price_poisha=v.price_poisha,
            price_display=format_tk(v.price_poisha),
            compare_at_price_poisha=v.compare_at_price_poisha,
            stock=v.stock,
            reserved=v.reserved,
            available=max(0, v.stock - v.reserved),
            weight_grams=v.weight_grams,
            swatch=v.swatch,
            is_active=v.is_active,
        )

    @staticmethod
    def _summary(
        product: Product,
        variants: list[ProductVariant],
        images: list[ProductImage],
        category_name: str = "",
    ) -> dict[str, Any]:
        live = [v for v in variants if v.is_active]
        first = next((i for i in images if i.variant_id is None), None)
        return {
            "id": product.id,
            "name": product.name,
            "slug": product.slug,
            "category_name": category_name,
            "sku": (live or variants)[0].sku if (live or variants) else None,
            "status": product.status,
            "rejection_reason": product.rejection_reason,
            "price_poisha": product.min_price_poisha,
            "price_display": format_tk(product.min_price_poisha),
            "stock_available": sum(max(0, v.stock - v.reserved) for v in live),
            "variant_count": len(live),
            "image_url": public_url(sized_key(first.key, 320)) if first else None,
            "created_at": product.created_at,
        }

    async def list_products(
        self, context: SellerContext, status: str | None, cursor: str | None, limit: int
    ) -> CursorPage[SellerProductSummary]:
        require_permission(context, "products")
        after = decode_keyset(cursor) if cursor else None
        rows = await self.repo.seller_products(context.seller_id, status, after, limit + 1)
        page, more = rows[:limit], len(rows) > limit
        ids = [p.id for p in page]
        variants = await self.repo.variants_for(ids, only_active=False)
        images = await self.repo.images_for(ids)
        names = {
            c.id: c.name for c in await self.repo.categories_by_ids([p.category_id for p in page])
        }
        items = [
            SellerProductSummary(
                **self._summary(
                    p,
                    [v for v in variants if v.product_id == p.id],
                    [i for i in images if i.product_id == p.id],
                    names.get(p.category_id, ""),
                )
            )
            for p in page
        ]
        next_cursor = (
            encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id)) if more else None
        )
        return CursorPage(items=items, next_cursor=next_cursor)

    async def get_product(self, context: SellerContext, product_id: uuid.UUID) -> SellerProductOut:
        require_permission(context, "products")
        return await self.detail_of(await self._own(context, product_id))

    async def detail_of(self, product: Product) -> SellerProductOut:
        """Everything about one product (its shop, or an admin who reviews it)."""
        variants = await self.repo.variants_for([product.id], only_active=False)
        images = await self.repo.images_for([product.id])
        category = await self.repo.categories_by_ids([product.category_id])
        return SellerProductOut(
            **self._summary(product, variants, images, category[0].name if category else ""),
            category_id=product.category_id,
            brand_id=product.brand_id,
            description=product.description,
            is_medicine=product.is_medicine,
            needs_prescription=product.needs_prescription,
            return_days=product.return_days,
            cod=product.cod,
            tint=product.tint,
            attributes=[
                AttributeOut(name=a.name, value=a.value)
                for a in await self.repo.attributes_for(product.id)
            ],
            variants=[self._variant_out(v) for v in variants],
            images=[
                SellerImageOut(
                    id=i.id,
                    variant_id=i.variant_id,
                    url=public_url(i.key) or "",
                    thumb_url=public_url(sized_key(i.key, 320)) or "",
                    alt=i.alt,
                )
                for i in images
            ],
        )

    # ------------------------------------------------------------------ products
    async def create_product(
        self, context: SellerContext, data: SellerProductIn
    ) -> SellerProductOut:
        """A new product starts as a draft. A shop may prepare drafts before it is approved."""
        require_permission(context, "products")
        limit = await self.sellers.product_limit(context.seller_id)
        if limit is not None and await self.repo.seller_product_count(context.seller_id) >= limit:
            raise PlanLimitReached(limit)
        _, medicine = await self._category(data.category_id)
        base = slugify(data.name)[:200] or "product"
        slug = base
        while await self.repo.get_product_by_slug_any(slug) is not None:
            slug = f"{base}-{secrets.token_hex(2)}"
        variants, seen = [], set()
        for v in data.variants:
            sku = await self._free_sku(v.sku, slug)
            if sku in seen:
                raise DuplicateSku(sku)
            seen.add(sku)
            variants.append(VariantIn(**{**v.model_dump(), "sku": sku}))
        product_id = await self.catalog.create_product(
            ProductIn(
                seller_id=context.seller_id,
                category_id=data.category_id,
                brand_id=data.brand_id,
                name=data.name,
                slug=slug,
                description=data.description,
                is_medicine=medicine,
                needs_prescription=data.needs_prescription and medicine,
                return_days=data.return_days,
                cod=data.cod,
                tint=data.tint,
                variants=variants,
                attributes=data.attributes,
            )
        )
        return await self.get_product(context, product_id)

    async def update_product(
        self, context: SellerContext, product_id: uuid.UUID, data: SellerProductUpdateIn
    ) -> SellerProductOut:
        require_permission(context, "products")
        product = await self._own(context, product_id)
        changes = data.model_dump(exclude_unset=True)
        # a value that cannot be empty and was sent as null is left as it is
        changes = {k: v for k, v in changes.items() if v is not None or k == "brand_id"}
        medicine = product.is_medicine
        if "category_id" in changes:
            _, medicine = await self._category(changes["category_id"])
        current_attributes = [
            {"name": a.name, "value": a.value} for a in await self.repo.attributes_for(product.id)
        ]
        if "description" in changes:
            changes["description"] = sanitize_html(changes["description"])
        changed = {
            k
            for k, v in changes.items()
            if (current_attributes if k == "attributes" else getattr(product, k)) != v
        }
        attributes = changes.pop("attributes", None)
        if attributes is not None:
            await self.repo.replace_attributes(
                product.id, [(a["name"], a["value"]) for a in attributes]
            )
        for key, value in changes.items():
            setattr(product, key, value)
        product.is_medicine = medicine
        product.needs_prescription = product.needs_prescription and medicine
        await self.repo.session.flush()
        if changed & REVIEWED_FIELDS:
            await self._review_again(context, product)
        await self.catalog.product_changed(product.id)
        return await self.get_product(context, product_id)

    async def delete_product(self, context: SellerContext, product_id: uuid.UUID) -> None:
        require_permission(context, "products")
        await self._own(context, product_id)
        await self.catalog.soft_delete(product_id)

    async def submit(self, context: SellerContext, product_id: uuid.UUID) -> SellerProductOut:
        """Send a draft (or a rejected product) for review. Only an approved shop may."""
        require_permission(context, "products")
        product = await self._own(context, product_id)
        await self.sellers.require_active(context.seller_id)
        if not await self.repo.variants_for([product.id]):
            raise LastVariant
        await self.catalog.set_status(product.id, "pending_review")
        return await self.get_product(context, product_id)

    # ------------------------------------------------------------------ variants
    async def add_variant(
        self, context: SellerContext, product_id: uuid.UUID, data: SellerVariantIn
    ) -> SellerProductOut:
        require_permission(context, "products")
        product = await self._own(context, product_id)
        existing = await self.repo.variants_for([product.id], only_active=False)
        if len(existing) >= MAX_VARIANTS:
            raise TooMany("variants", MAX_VARIANTS)
        values = {**data.model_dump(), "sku": await self._free_sku(data.sku, product.slug)}
        await self.repo.add_variant(
            ProductVariant(product_id=product.id, sort_order=len(existing), **values)
        )
        await self.repo.refresh_price_summary(product.id)
        await self.catalog.product_changed(product.id)
        return await self.get_product(context, product_id)

    async def _own_variant(
        self, context: SellerContext, product_id: uuid.UUID, variant_id: uuid.UUID
    ) -> tuple[Product, ProductVariant]:
        product = await self._own(context, product_id)
        variants = await self.repo.variants_for([product.id], only_active=False)
        variant = next((v for v in variants if v.id == variant_id), None)
        if variant is None:
            raise VariantNotFound(variant_id)
        return product, variant

    async def _keep_one_variant(self, product_id: uuid.UUID, leaving: uuid.UUID) -> None:
        if not [v for v in await self.repo.variants_for([product_id]) if v.id != leaving]:
            raise LastVariant

    async def update_variant(
        self,
        context: SellerContext,
        product_id: uuid.UUID,
        variant_id: uuid.UUID,
        data: SellerVariantUpdateIn,
    ) -> SellerProductOut:
        require_permission(context, "products")
        product, variant = await self._own_variant(context, product_id, variant_id)
        changes = data.model_dump(exclude_unset=True)
        nullable = {"compare_at_price_poisha", "swatch"}
        changes = {k: v for k, v in changes.items() if v is not None or k in nullable}
        if "sku" in changes and changes["sku"] != variant.sku:
            await self._free_sku(changes["sku"], product.slug)
        if changes.get("is_active") is False and variant.is_active:
            await self._keep_one_variant(product.id, variant.id)
        for key, value in changes.items():
            setattr(variant, key, value)
        if variant.compare_at_price_poisha and (
            variant.compare_at_price_poisha <= variant.price_poisha
        ):
            variant.compare_at_price_poisha = None  # no longer a discount
        await self.repo.session.flush()
        await self.repo.refresh_price_summary(product.id)
        await self.catalog.product_changed(product.id)
        return await self.get_product(context, product_id)

    async def remove_variant(
        self, context: SellerContext, product_id: uuid.UUID, variant_id: uuid.UUID
    ) -> SellerProductOut:
        """Switched off, not deleted: old orders still point to it."""
        return await self.update_variant(
            context, product_id, variant_id, SellerVariantUpdateIn(is_active=False)
        )

    # ------------------------------------------------------------------ pictures
    async def add_image(
        self, context: SellerContext, product_id: uuid.UUID, data: SellerImageIn
    ) -> None:
        require_permission(context, "products")
        product = await self._own(context, product_id)
        if data.variant_id is not None:
            await self._own_variant(context, product_id, data.variant_id)
        if len(await self.repo.images_for([product.id])) >= MAX_IMAGES:
            raise TooMany("pictures", MAX_IMAGES)
        await self.catalog.confirm_upload(
            context.user.id,
            data.key,
            product_id=product.id,
            variant_id=data.variant_id,
            alt=data.alt,
        )
        await self._review_again(context, product)

    async def remove_image(
        self, context: SellerContext, product_id: uuid.UUID, image_id: uuid.UUID
    ) -> SellerProductOut:
        require_permission(context, "products")
        product = await self._own(context, product_id)
        image = next(
            (i for i in await self.repo.images_for([product.id]) if i.id == image_id), None
        )
        if image is None:
            raise ImageNotFound
        await self.repo.session.delete(image)
        await self.repo.session.flush()
        await self.catalog.product_changed(product.id)
        return await self.get_product(context, product_id)

    async def order_images(
        self, context: SellerContext, product_id: uuid.UUID, image_ids: list[uuid.UUID]
    ) -> SellerProductOut:
        """Put the pictures in the order given: the first is the cover (what the shop window shows)."""
        require_permission(context, "products")
        product = await self._own(context, product_id)
        images = await self.repo.images_for([product.id])
        if sorted(image_ids) != sorted(i.id for i in images):
            raise ImageOrderMismatch
        by_id = {i.id: i for i in images}
        for place, image_id in enumerate(image_ids):
            by_id[image_id].sort_order = place
        await self.repo.session.flush()
        await self.catalog.product_changed(product.id)
        return await self.get_product(context, product_id)

    # ------------------------------------------------------------------ stock
    def _inventory_item(
        self, variant: ProductVariant, product: Product, image: ProductImage | None, low: int
    ) -> InventoryItem:
        available = max(0, variant.stock - variant.reserved)
        return InventoryItem(
            variant_id=variant.id,
            product_id=product.id,
            product_name=product.name,
            product_status=product.status,
            variant_name=variant.name,
            sku=variant.sku,
            stock=variant.stock,
            reserved=variant.reserved,
            available=available,
            low=available <= low,
            image_url=public_url(sized_key(image.key, 320)) if image else None,
        )

    async def inventory(
        self, context: SellerContext, cursor: str | None, limit: int
    ) -> CursorPage[InventoryItem]:
        """The shop's variants, the ones running out first."""
        require_permission(context, "products")
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (int(value), uuid.UUID(last_id))
        rows = await self.repo.seller_inventory(context.seller_id, after, limit + 1)
        page, more = rows[:limit], len(rows) > limit
        images = await self.repo.images_for(list({p.id for _, p in page}))
        low = self.catalog.low_stock_threshold()
        items = [
            self._inventory_item(v, p, next((i for i in images if i.product_id == p.id), None), low)
            for v, p in page
        ]
        next_cursor = (
            encode_keyset(page[-1][0].stock - page[-1][0].reserved, str(page[-1][0].id))
            if more
            else None
        )
        return CursorPage(items=items, next_cursor=next_cursor)

    async def set_stock(
        self, context: SellerContext, variant_id: uuid.UUID, stock: int, reason: str
    ) -> InventoryItem:
        """Set the number on the shelf. It cannot go below what is held for open orders."""
        require_permission(context, "products")
        found = await self.repo.seller_variant_for_update(context.seller_id, variant_id)
        if found is None:
            raise VariantNotFound(variant_id)
        variant, product = found
        if stock < variant.reserved:
            raise BelowReserved(variant.reserved)
        change = stock - variant.stock
        if change:
            variant.stock = stock
            await self.repo.add_stock_movement(
                StockMovement(
                    variant_id=variant.id,
                    change=change,
                    reason=reason,
                    actor_id=context.user.id,
                )
            )
            await self.catalog.product_changed(product.id)
        images = await self.repo.images_for([product.id])
        return self._inventory_item(
            variant,
            product,
            images[0] if images else None,
            self.catalog.low_stock_threshold(),
        )
