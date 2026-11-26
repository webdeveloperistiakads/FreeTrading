"""All database queries for promotions.

Phase: 3
"""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.promotions.models import Coupon, FlashSale, FlashSaleItem


class PromotionsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def current_sale(self, now: datetime) -> FlashSale | None:
        return (
            await self.session.execute(
                select(FlashSale)
                .where(
                    FlashSale.is_active.is_(True),
                    FlashSale.starts_at <= now,
                    FlashSale.ends_at > now,
                )
                .order_by(FlashSale.ends_at)
                .limit(1)
            )
        ).scalar_one_or_none()

    async def items(self, sale_id: uuid.UUID) -> list[FlashSaleItem]:
        result = await self.session.execute(
            select(FlashSaleItem)
            .where(FlashSaleItem.flash_sale_id == sale_id)
            .order_by(FlashSaleItem.created_at)
        )
        return list(result.scalars())

    async def items_for_variants(
        self, sale_id: uuid.UUID, variant_ids: list[uuid.UUID]
    ) -> list[FlashSaleItem]:
        if not variant_ids:
            return []
        result = await self.session.execute(
            select(FlashSaleItem).where(
                FlashSaleItem.flash_sale_id == sale_id, FlashSaleItem.variant_id.in_(variant_ids)
            )
        )
        return list(result.scalars())

    async def get_sale(self, title: str) -> FlashSale | None:
        return (
            await self.session.execute(select(FlashSale).where(FlashSale.title == title))
        ).scalar_one_or_none()

    async def save_sale(self, sale: FlashSale) -> FlashSale:
        self.session.add(sale)
        await self.session.flush()
        return sale

    async def get_item(self, sale_id: uuid.UUID, variant_id: uuid.UUID) -> FlashSaleItem | None:
        return (
            await self.session.execute(
                select(FlashSaleItem).where(
                    FlashSaleItem.flash_sale_id == sale_id, FlashSaleItem.variant_id == variant_id
                )
            )
        ).scalar_one_or_none()

    async def add_item(self, item: FlashSaleItem) -> FlashSaleItem:
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_coupon(self, code: str) -> Coupon | None:
        return (
            await self.session.execute(select(Coupon).where(Coupon.code == code.upper()))
        ).scalar_one_or_none()

    async def add_coupon(self, coupon: Coupon) -> Coupon:
        self.session.add(coupon)
        await self.session.flush()
        return coupon
