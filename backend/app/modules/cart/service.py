"""Business rules for cart; the only place other modules may call.

Phase: 4

A line holds 1 to 10 units of one variant. Prices are always read live; price_at_add only lets
the site say "the price changed". A running flash sale gives its price while it has stock.
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.core.money import format_tk
from app.modules.cart.exceptions import (
    CartItemNotFound,
    ItemInactive,
    NotEnoughStock,
    QuantityLimit,
    VariantNotFound,
)
from app.modules.cart.models import MAX_QTY, CartItem
from app.modules.cart.repository import CartRepository
from app.modules.cart.schemas import (
    CartItemOut,
    CartLineRef,
    CartOut,
    CartSellerGroup,
    CartWarning,
)
from app.modules.catalog.schemas import SellableVariant
from app.modules.catalog.service import CatalogService
from app.modules.promotions.schemas import FlashOffer
from app.modules.promotions.service import PromotionsService
from app.modules.sellers.service import SellersService

CART_LIFETIME = timedelta(days=30)


def live_price(variant: SellableVariant, offer: FlashOffer | None) -> int:
    """What one unit costs now."""
    return offer.sale_price_poisha if offer and offer.left > 0 else variant.price_poisha


class CartService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: CartRepository,
        catalog: CatalogService,
        promotions: PromotionsService,
        sellers: SellersService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.promotions = promotions
        self.sellers = sellers

    # ------------------------------------------------------------------ reading
    async def lines(self, user_id: uuid.UUID) -> list[CartLineRef]:
        cart = await self.repo.get_cart(user_id)
        if cart is None:
            return []
        return [
            CartLineRef(i.id, i.variant_id, i.qty, i.price_at_add_poisha)
            for i in await self.repo.items(cart.id)
        ]

    async def lock(self, user_id: uuid.UUID) -> list[CartLineRef]:
        """Lock the cart for the rest of the transaction (checkout) and return its lines."""
        await self.repo.lock_cart(user_id)
        return await self.lines(user_id)

    async def view(self, user_id: uuid.UUID) -> CartOut:
        lines = await self.lines(user_id)
        ids = [line.variant_id for line in lines]
        variants = await self.catalog.sellable_variants(ids)
        offers = await self.promotions.flash_offers(ids)
        shops = await self.sellers.get_summaries(list({v.seller_id for v in variants.values()}))

        grouped: dict[uuid.UUID, list[CartItemOut]] = {}
        for line in lines:
            variant = variants[line.variant_id]
            offer = offers.get(line.variant_id)
            price = live_price(variant, offer)
            warnings: list[CartWarning] = []
            max_qty = min(MAX_QTY, variant.available)
            if offer and offer.left > 0:
                max_qty = min(max_qty, offer.left, offer.per_user_limit)
                if line.qty > min(offer.left, offer.per_user_limit):
                    warnings.append(
                        CartWarning(
                            code="flash_limit",
                            message=f"Flash sale: at most {min(offer.left, offer.per_user_limit)} "
                            "of this item.",
                        )
                    )
            if not variant.active:
                max_qty = 0
                warnings.append(
                    CartWarning(code="inactive", message="This product is not for sale right now.")
                )
            elif line.qty > variant.available:
                warnings.append(
                    CartWarning(
                        code="out_of_stock",
                        message=f"Only {variant.available} left in stock."
                        if variant.available
                        else "This item is out of stock.",
                    )
                )
            if price != line.price_at_add_poisha:
                warnings.append(
                    CartWarning(
                        code="price_changed",
                        message=f"The price changed from {format_tk(line.price_at_add_poisha)} "
                        f"to {format_tk(price)}.",
                    )
                )
            total = price * line.qty
            grouped.setdefault(variant.seller_id, []).append(
                CartItemOut(
                    id=line.item_id,
                    variant_id=line.variant_id,
                    product_id=variant.product_id,
                    product_slug=variant.product_slug,
                    product_name=variant.product_name,
                    variant_name=variant.variant_name,
                    image_url=variant.image_url,
                    qty=line.qty,
                    unit_price_poisha=price,
                    unit_price_display=format_tk(price),
                    price_at_add_poisha=line.price_at_add_poisha,
                    line_total_poisha=total,
                    line_total_display=format_tk(total),
                    available=variant.available,
                    max_qty=max(0, max_qty),
                    needs_prescription=variant.needs_prescription,
                    warnings=warnings,
                )
            )

        groups = []
        for seller_id, items in grouped.items():
            shop = shops.get(seller_id)
            subtotal = sum(i.line_total_poisha for i in items)
            groups.append(
                CartSellerGroup(
                    seller_id=seller_id,
                    seller_slug=shop.slug if shop else "",
                    seller_name=shop.name if shop else "",
                    subtotal_poisha=subtotal,
                    subtotal_display=format_tk(subtotal),
                    items=items,
                )
            )
        subtotal = sum(g.subtotal_poisha for g in groups)
        return CartOut(
            groups=groups,
            item_count=sum(line.qty for line in lines),
            subtotal_poisha=subtotal,
            subtotal_display=format_tk(subtotal),
        )

    # ------------------------------------------------------------------ changing
    async def _checked_price(self, variant_id: uuid.UUID, qty: int) -> int:
        """Make sure qty units can be bought now and return the unit price."""
        variant = (await self.catalog.sellable_variants([variant_id])).get(variant_id)
        if variant is None:
            raise VariantNotFound(variant_id)
        if not variant.active:
            raise ItemInactive(variant_id)
        if qty > MAX_QTY:
            raise QuantityLimit(MAX_QTY)
        if qty > variant.available:
            raise NotEnoughStock(variant.available)
        offer = (await self.promotions.flash_offers([variant_id])).get(variant_id)
        if offer and offer.left > 0 and qty > offer.per_user_limit:
            raise QuantityLimit(offer.per_user_limit)
        return live_price(variant, offer)

    async def add_item(self, user_id: uuid.UUID, variant_id: uuid.UUID, qty: int) -> CartOut:
        """Add the variant, or add to the quantity when it is already there."""
        cart = await self.repo.lock_cart(user_id)
        existing = next(
            (i for i in await self.repo.items(cart.id) if i.variant_id == variant_id), None
        )
        wanted = qty + (existing.qty if existing else 0)
        price = await self._checked_price(variant_id, wanted)
        if existing:
            existing.qty, existing.price_at_add_poisha = wanted, price
        else:
            await self.repo.add_item(
                CartItem(
                    cart_id=cart.id, variant_id=variant_id, qty=wanted, price_at_add_poisha=price
                )
            )
        await self.repo.touch(cart)
        return await self.view(user_id)

    async def set_quantity(self, user_id: uuid.UUID, item_id: uuid.UUID, qty: int) -> CartOut:
        cart = await self.repo.lock_cart(user_id)
        item = next((i for i in await self.repo.items(cart.id) if i.id == item_id), None)
        if item is None:
            raise CartItemNotFound(item_id)
        if qty > item.qty:  # lowering is always allowed, even if the stock has run low
            await self._checked_price(item.variant_id, qty)
        item.qty = qty
        await self.repo.touch(cart)
        return await self.view(user_id)

    async def remove_item(self, user_id: uuid.UUID, item_id: uuid.UUID) -> CartOut:
        cart = await self.repo.lock_cart(user_id)
        if not await self.repo.delete_items(cart.id, [item_id]):
            raise CartItemNotFound(item_id)
        await self.repo.touch(cart)
        return await self.view(user_id)

    async def remove_lines(self, user_id: uuid.UUID, item_ids: list[uuid.UUID]) -> None:
        """Checkout: these lines became an order."""
        cart = await self.repo.lock_cart(user_id)
        await self.repo.delete_items(cart.id, item_ids)
        await self.repo.touch(cart)

    async def clear(self, user_id: uuid.UUID) -> CartOut:
        cart = await self.repo.lock_cart(user_id)
        await self.repo.delete_items(cart.id, None)
        await self.repo.touch(cart)
        return await self.view(user_id)

    async def expire_old_carts(self, now: datetime | None = None) -> int:
        """Empty carts untouched for 30 days. Returns how many items were removed."""
        return await self.repo.empty_untouched((now or datetime.now(UTC)) - CART_LIFETIME)
