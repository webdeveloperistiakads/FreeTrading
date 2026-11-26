"""Business rules for promotions; the only place other modules may call.

Phase: 3 (flash sales, coupon records), 4 (applying coupons at checkout)
"""

import uuid
from datetime import UTC, datetime, timedelta

from app.core import events
from app.modules.promotions.models import Coupon, FlashSale, FlashSaleItem
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.schemas import FlashPrice, FlashSaleOut

FLASH_SALE_CHANGED = "flash_sale_changed"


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
