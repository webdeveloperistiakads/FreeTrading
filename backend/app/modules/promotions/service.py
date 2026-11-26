"""Business rules for promotions; the only place other modules may call.

Phase: 3 (flash sales, coupon records), 4 (applying coupons at checkout)
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from redis.exceptions import RedisError

from app.core import events
from app.core.redis import get_redis
from app.modules.promotions.exceptions import (
    CouponBelowMinimum,
    CouponInvalid,
    CouponUsedUp,
    FlashSoldOut,
)
from app.modules.promotions.models import Coupon, CouponRedemption, FlashSale, FlashSaleItem
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.schemas import CouponQuote, FlashOffer, FlashPrice, FlashSaleOut

FLASH_SALE_CHANGED = "flash_sale_changed"
# The counter is rebuilt from the database after this long, so a drifted value heals itself.
COUNTER_TTL = 60 * 60

logger = logging.getLogger("freya.promotions")


def flash_counter_key(item_id: uuid.UUID) -> str:
    return f"flash:{item_id}:left"


def split_discount(total: int, parts: dict[uuid.UUID, int]) -> dict[uuid.UUID, int]:
    """Share `total` over the parts in proportion, in whole poisha. The shares add up exactly."""
    base = sum(parts.values())
    if total <= 0 or base <= 0:
        return {key: 0 for key in parts}
    shares = {key: total * value // base for key, value in parts.items()}
    left = total - sum(shares.values())
    for key in sorted(parts, key=lambda k: (-parts[k], str(k))):
        if left <= 0:
            break
        shares[key] += 1
        left -= 1
    return shares


def _price(item: FlashSaleItem) -> FlashPrice:
    return FlashPrice(
        variant_id=item.variant_id,
        sale_price_poisha=item.sale_price_poisha,
        stock_limit=item.stock_limit,
        sold=item.sold,
        per_user_limit=item.per_user_limit,
    )


class PromotionsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PromotionsRepository) -> None:
        self.repo = repo

    async def current_flash_sale(self) -> FlashSaleOut | None:
        """The flash sale that is running right now, with its items, or None."""
        sale = await self.repo.current_sale(datetime.now(UTC))
        if sale is None:
            return None
        items = await self.repo.items(sale.id)
        return FlashSaleOut(
            id=sale.id,
            title=sale.title,
            starts_at=sale.starts_at,
            ends_at=sale.ends_at,
            items=[_price(i) for i in items],
        )

    async def flash_prices(self, variant_ids: list[uuid.UUID]) -> dict[uuid.UUID, FlashPrice]:
        """Flash prices of these variants in the running sale (variants not on sale are left out)."""
        sale = await self.repo.current_sale(datetime.now(UTC))
        if sale is None:
            return {}
        items = await self.repo.items_for_variants(sale.id, variant_ids)
        return {i.variant_id: _price(i) for i in items if i.sold < i.stock_limit}

    async def upsert_flash_sale(
        self, title: str, ends_in: timedelta, items: list[tuple[uuid.UUID, int, int, int]]
    ) -> uuid.UUID:
        """Create or refresh a sale that started a minute ago and ends in `ends_in`.

        items are (variant_id, sale_price_poisha, stock_limit, sold). Used by the seed script and admin.
        """
        now = datetime.now(UTC)
        sale = await self.repo.get_sale(title)
        if sale is None:
            sale = FlashSale(title=title, starts_at=now, ends_at=now + ends_in)
        sale.starts_at = now - timedelta(minutes=1)
        sale.ends_at = now + ends_in
        sale.is_active = True
        await self.repo.save_sale(sale)
        for variant_id, price, limit, sold in items:
            item = await self.repo.get_item(sale.id, variant_id)
            if item is None:
                item = FlashSaleItem(
                    flash_sale_id=sale.id,
                    variant_id=variant_id,
                    sale_price_poisha=price,
                    stock_limit=limit,
                )
                await self.repo.add_item(item)
            item.sale_price_poisha, item.stock_limit, item.sold = price, limit, sold
        await events.publish(FLASH_SALE_CHANGED, {})  # cached product pages show the sale price
        return sale.id

    async def create_coupon(self, code: str, kind: str, value: int, **fields: object) -> Coupon:
        coupon = Coupon(code=code.upper(), type=kind, value=value, **fields)
        return await self.repo.add_coupon(coupon)

    async def get_coupon(self, code: str) -> Coupon | None:
        return await self.repo.get_coupon(code)

    # ------------------------------------------------------------------ flash stock at checkout
    async def flash_offers(self, variant_ids: list[uuid.UUID]) -> dict[uuid.UUID, FlashOffer]:
        """Offers of the running sale for these variants, including sold out ones."""
        sale = await self.repo.current_sale(datetime.now(UTC))
        if sale is None:
            return {}
        return {
            i.variant_id: FlashOffer(
                item_id=i.id,
                variant_id=i.variant_id,
                sale_price_poisha=i.sale_price_poisha,
                left=max(0, i.stock_limit - i.sold),
                per_user_limit=i.per_user_limit,
            )
            for i in await self.repo.items_for_variants(sale.id, variant_ids)
        }

    async def reserve_flash(self, offer: FlashOffer, qty: int) -> None:
        """Take qty units of flash stock: the Redis counter first (fast refusal), then the row.

        Raises sold_out. The counter is given back if the transaction later fails.
        """
        took_counter = await self._take_counter(offer, qty)
        item = await self.repo.lock_item(offer.item_id)
        if item is None or item.sold + qty > item.stock_limit:
            if took_counter:
                await self._return_counter(offer.item_id, qty)
            left = 0 if item is None else max(0, item.stock_limit - item.sold)
            raise FlashSoldOut(offer.variant_id, left)
        item.sold += qty
        await self.repo.session.flush()
        if took_counter:
            events.on_rollback(lambda: self._return_counter(offer.item_id, qty))
        await events.publish(FLASH_SALE_CHANGED, {})

    async def _take_counter(self, offer: FlashOffer, qty: int) -> bool:
        """DECRBY; below zero means sold out (and the units are put back). False when Redis is
        down: the database row lock still prevents overselling."""
        key = flash_counter_key(offer.item_id)
        try:
            redis = get_redis()
            await redis.set(key, offer.left, nx=True, ex=COUNTER_TTL)
            left = int(await redis.decrby(key, qty))
            if left < 0:
                await redis.incrby(key, qty)
                raise FlashSoldOut(offer.variant_id, max(0, left + qty))
        except RedisError as exc:
            logger.warning("flash counter unavailable", extra={"error": str(exc)})
            return False
        return True

    async def _return_counter(self, item_id: uuid.UUID, qty: int) -> None:
        key = flash_counter_key(item_id)
        try:
            redis = get_redis()
            if await redis.exists(key):
                await redis.incrby(key, qty)
        except RedisError as exc:
            logger.warning("flash counter unavailable", extra={"error": str(exc)})

    async def release_flash(self, item_id: uuid.UUID, qty: int) -> None:
        """A cancelled or returned flash purchase goes back on sale. The counter is simply
        dropped, so the next buyer rebuilds it from the database."""
        item = await self.repo.lock_item(item_id)
        if item is None:
            return
        item.sold = max(0, item.sold - qty)
        await self.repo.session.flush()
        try:
            await get_redis().delete(flash_counter_key(item_id))
        except RedisError as exc:
            logger.warning("flash counter unavailable", extra={"error": str(exc)})
        await events.publish(FLASH_SALE_CHANGED, {})

    # ------------------------------------------------------------------ coupons
    async def quote_coupon(
        self,
        code: str,
        user_id: uuid.UUID,
        subtotals: dict[uuid.UUID, int],
        *,
        lock: bool = False,
    ) -> CouponQuote:
        """What this code takes off a cart with these per-shop subtotals. Raises coupon_invalid.

        lock=True (placing the order) locks the coupon row so usage limits cannot be passed by
        two orders at the same moment. The discount never touches the delivery fee.
        """
        coupon = await self.repo.get_coupon(code.strip())
        if coupon is not None and lock:
            coupon = await self.repo.lock_coupon(coupon.id)
        now = datetime.now(UTC)
        if coupon is None or not coupon.is_active:
            raise CouponInvalid
        if coupon.starts_at and coupon.starts_at > now:
            raise CouponInvalid("This voucher is not active yet.")
        if coupon.ends_at and coupon.ends_at <= now:
            raise CouponInvalid("This voucher has expired.")
        eligible = {
            seller: amount
            for seller, amount in subtotals.items()
            if coupon.seller_id is None or seller == coupon.seller_id
        }
        base = sum(eligible.values())
        if base <= 0:
            raise CouponInvalid("This voucher does not apply to anything in your cart.")
        if base < coupon.min_order_poisha:
            raise CouponBelowMinimum(coupon.min_order_poisha)
        if (
            coupon.usage_limit is not None
            and await self.repo.count_redemptions(coupon.id) >= coupon.usage_limit
        ):
            raise CouponUsedUp
        if await self.repo.count_redemptions(coupon.id, user_id) >= coupon.per_user_limit:
            raise CouponUsedUp("You have already used this voucher.")
        amount = base * coupon.value // 100 if coupon.type == "percent" else coupon.value
        if coupon.max_discount_poisha is not None:
            amount = min(amount, coupon.max_discount_poisha)
        amount = max(0, min(amount, base))
        shares = split_discount(amount, eligible)
        return CouponQuote(
            coupon_id=coupon.id,
            code=coupon.code,
            discount_poisha=amount,
            by_seller={seller: shares.get(seller, 0) for seller in subtotals},
        )

    async def redeem_coupon(
        self, quote: CouponQuote, user_id: uuid.UUID, order_id: uuid.UUID
    ) -> None:
        await self.repo.add_redemption(
            CouponRedemption(
                coupon_id=quote.coupon_id,
                user_id=user_id,
                order_id=order_id,
                discount_poisha=quote.discount_poisha,
            )
        )

    async def change_redemption(self, order_id: uuid.UUID, discount_poisha: int) -> None:
        """Part of the order was cancelled: the voucher took off less."""
        await self.repo.set_redemption_discount(order_id, discount_poisha)

    async def release_coupon(self, order_id: uuid.UUID) -> None:
        """The whole order was cancelled: the voucher may be used again."""
        await self.repo.delete_redemption(order_id)
