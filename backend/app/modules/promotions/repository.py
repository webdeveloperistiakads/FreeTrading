"""All database queries for promotions.

Phase: 3
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.promotions.models import Coupon, CouponRedemption, FlashSale, FlashSaleItem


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

    async def lock_item(self, item_id: uuid.UUID) -> FlashSaleItem | None:
        return (
            await self.session.execute(
                select(FlashSaleItem)
                .where(FlashSaleItem.id == item_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    async def lock_coupon(self, coupon_id: uuid.UUID) -> Coupon | None:
        return (
            await self.session.execute(
                select(Coupon)
                .where(Coupon.id == coupon_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    async def count_redemptions(
        self, coupon_id: uuid.UUID, user_id: uuid.UUID | None = None
    ) -> int:
        query = select(func.count()).where(CouponRedemption.coupon_id == coupon_id)
        if user_id is not None:
            query = query.where(CouponRedemption.user_id == user_id)
        return int((await self.session.execute(query)).scalar_one())

    async def add_redemption(self, redemption: CouponRedemption) -> None:
        self.session.add(redemption)
        await self.session.flush()

    async def set_redemption_discount(self, order_id: uuid.UUID, discount_poisha: int) -> None:
        row = (
            await self.session.execute(
                select(CouponRedemption).where(CouponRedemption.order_id == order_id)
            )
        ).scalar_one_or_none()
        if row is not None:
            row.discount_poisha = discount_poisha
            await self.session.flush()

    async def delete_redemption(self, order_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(CouponRedemption).where(CouponRedemption.order_id == order_id)
        )

    # ------------------------------------------------------------------ admin
    async def all_sales(self) -> list[FlashSale]:
        query = select(FlashSale).order_by(FlashSale.starts_at.desc(), FlashSale.id)
        return list((await self.session.execute(query.limit(200))).scalars())

    async def sale(self, sale_id: uuid.UUID) -> FlashSale | None:
        return await self.session.get(FlashSale, sale_id, with_for_update=True)

    async def remove_item(self, item: FlashSaleItem) -> None:
        await self.session.delete(item)
        await self.session.flush()

    async def all_coupons(self) -> list[Coupon]:
        query = select(Coupon).order_by(Coupon.created_at.desc(), Coupon.code)
        return list((await self.session.execute(query.limit(500))).scalars())

    async def coupon(self, coupon_id: uuid.UUID) -> Coupon | None:
        return await self.session.get(Coupon, coupon_id, with_for_update=True)

    async def flush(self) -> None:
        await self.session.flush()
