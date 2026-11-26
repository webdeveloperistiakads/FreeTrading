"""What an admin edits: flash sales (with their items) and vouchers.

Phase: 6

A sale item that already sold keeps its row (orders point at it), and nothing is erased: a sale
or voucher is switched off. Every change writes an audit row.
"""

import uuid
from typing import Any

from app.core import events
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.catalog.service import CatalogService
from app.modules.promotions.exceptions import (
    CouponCodeTaken,
    CouponNotFound,
    FlashSaleNotFound,
    InvalidPromotion,
)
from app.modules.promotions.models import Coupon, FlashSale, FlashSaleItem
from app.modules.promotions.repository import PromotionsRepository
from app.modules.promotions.schemas import (
    CouponAdminOut,
    CouponIn,
    FlashItemAdminOut,
    FlashSaleAdminOut,
    FlashSaleIn,
)
from app.modules.promotions.service import FLASH_SALE_CHANGED, flash_counter_key
from app.modules.sellers.service import SellersService


class PromotionsAdminService:
    def __init__(
        self,
        repo: PromotionsRepository,
        catalog: CatalogService,
        sellers: SellersService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.sellers = sellers
        self.admin = admin

    # ------------------------------------------------------------------ flash sales
    async def _sale_out(self, sale: FlashSale) -> FlashSaleAdminOut:
        return FlashSaleAdminOut(
            id=sale.id,
            title=sale.title,
            starts_at=sale.starts_at,
            ends_at=sale.ends_at,
            is_active=sale.is_active,
            items=[
                FlashItemAdminOut(
                    variant_id=i.variant_id,
                    sale_price_poisha=i.sale_price_poisha,
                    stock_limit=i.stock_limit,
                    per_user_limit=i.per_user_limit,
                    sold=i.sold,
                )
                for i in await self.repo.items(sale.id)
            ],
        )

    async def sales(self) -> list[FlashSaleAdminOut]:
        return [await self._sale_out(s) for s in await self.repo.all_sales()]

    async def save_sale(
        self, data: FlashSaleIn, staff: Staff, sale_id: uuid.UUID | None = None
    ) -> FlashSaleAdminOut:
        if data.ends_at <= data.starts_at:
            raise InvalidPromotion("The sale must end after it starts.")
        ids = [i.variant_id for i in data.items]
        if len(set(ids)) != len(ids):
            raise InvalidPromotion("A product variant is listed twice.")
        prices = await self.catalog.variant_prices(ids)
        for item in data.items:
            if item.variant_id not in prices:
                raise InvalidPromotion("One of the product variants does not exist.")
            if item.sale_price_poisha >= prices[item.variant_id]:
                raise InvalidPromotion("A sale price must be lower than the normal price.")
        sale = await self.repo.sale(sale_id) if sale_id else None
        if sale_id and sale is None:
            raise FlashSaleNotFound
        before = (await self._sale_out(sale)).model_dump(mode="json") if sale else None
        if sale is None:
            sale = FlashSale(title=data.title, starts_at=data.starts_at, ends_at=data.ends_at)
        sale.title, sale.starts_at, sale.ends_at = data.title, data.starts_at, data.ends_at
        sale.is_active = data.is_active
        await self.repo.save_sale(sale)
        existing = {i.variant_id: i for i in await self.repo.items(sale.id)}
        for variant_id, old in existing.items():
            if variant_id not in ids:
                if old.sold > 0:
                    raise InvalidPromotion(
                        "An item that has already sold cannot be removed. Lower its limit instead."
                    )
                await self.repo.remove_item(old)
        for item in data.items:
            row = existing.get(item.variant_id)
            if row is None:
                await self.repo.add_item(FlashSaleItem(flash_sale_id=sale.id, **item.model_dump()))
                continue
            row.sale_price_poisha = item.sale_price_poisha
            # never below what is already sold
            row.stock_limit = max(item.stock_limit, row.sold)
            row.per_user_limit = item.per_user_limit
        await self.repo.flush()
        out = await self._sale_out(sale)
        await self._audit(
            staff,
            "flash_sale.change" if before else "flash_sale.add",
            "flash_sale",
            sale.id,
            before=before,
            after=out.model_dump(mode="json"),
        )
        await self._forget_counters([i.id for i in await self.repo.items(sale.id)])
        return out

    async def stop_sale(self, sale_id: uuid.UUID, staff: Staff) -> None:
        sale = await self.repo.sale(sale_id)
        if sale is None:
            raise FlashSaleNotFound
        sale.is_active = False
        await self.repo.flush()
        await self._audit(
            staff, "flash_sale.stop", "flash_sale", sale.id, after={"is_active": False}
        )
        await self._forget_counters([])

    async def _forget_counters(self, item_ids: list[uuid.UUID]) -> None:
        """The fast stock counters are rebuilt from the database after the commit."""
        await events.publish(
            FLASH_SALE_CHANGED, {"counter_keys": [flash_counter_key(i) for i in item_ids]}
        )

    # ------------------------------------------------------------------ vouchers
    async def _coupon_out(self, row: Coupon) -> CouponAdminOut:
        return CouponAdminOut(
            id=row.id,
            code=row.code,
            type=row.type,
            value=row.value,
            min_order_poisha=row.min_order_poisha,
            max_discount_poisha=row.max_discount_poisha,
            starts_at=row.starts_at,
            ends_at=row.ends_at,
            usage_limit=row.usage_limit,
            per_user_limit=row.per_user_limit,
            seller_id=row.seller_id,
            is_active=row.is_active,
            used=await self.repo.count_redemptions(row.id),
        )

    async def coupons(self) -> list[CouponAdminOut]:
        return [await self._coupon_out(c) for c in await self.repo.all_coupons()]

    async def save_coupon(
        self, data: CouponIn, staff: Staff, coupon_id: uuid.UUID | None = None
    ) -> CouponAdminOut:
        if data.type == "percent" and data.value > 100:
            raise InvalidPromotion("A percentage cannot be more than 100.")
        if data.starts_at and data.ends_at and data.ends_at <= data.starts_at:
            raise InvalidPromotion("The voucher must end after it starts.")
        if data.seller_id is not None:
            await self.sellers.require_exists(data.seller_id)
        row = await self.repo.coupon(coupon_id) if coupon_id else None
        if coupon_id and row is None:
            raise CouponNotFound
        values: dict[str, Any] = {**data.model_dump(), "code": data.code.upper()}
        same = await self.repo.get_coupon(values["code"])
        if same is not None and (row is None or same.id != row.id):
            raise CouponCodeTaken
        before = (await self._coupon_out(row)).model_dump(mode="json") if row else None
        if row is None:
            row = await self.repo.add_coupon(Coupon(**values))
        else:
            for key, value in values.items():
                setattr(row, key, value)
            await self.repo.flush()
        out = await self._coupon_out(row)
        await self._audit(
            staff,
            "coupon.change" if before else "coupon.add",
            "coupon",
            row.id,
            before=before,
            after=out.model_dump(mode="json"),
        )
        return out

    async def stop_coupon(self, coupon_id: uuid.UUID, staff: Staff) -> None:
        row = await self.repo.coupon(coupon_id)
        if row is None:
            raise CouponNotFound
        row.is_active = False
        await self.repo.flush()
        await self._audit(staff, "coupon.stop", "coupon", row.id, after={"is_active": False})

    async def _audit(
        self,
        staff: Staff,
        action: str,
        entity: str,
        entity_id: uuid.UUID,
        *,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type=entity,
            entity_id=str(entity_id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
