"""Admin: flash sales and vouchers. Admins only.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import may
from app.modules.admin.schemas import Staff
from app.modules.promotions.admin_service import PromotionsAdminService
from app.modules.promotions.dependencies import get_promotions_admin
from app.modules.promotions.schemas import (
    CouponAdminOut,
    CouponIn,
    FlashSaleAdminOut,
    FlashSaleIn,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Service = Annotated[PromotionsAdminService, Depends(get_promotions_admin)]


@router.get("/flash-sales", response_model=list[FlashSaleAdminOut], summary="Flash sales")
async def sales(
    staff: Annotated[Staff, may("growth")], service: Service
) -> list[FlashSaleAdminOut]:
    return await service.sales()


@router.post(
    "/flash-sales", response_model=FlashSaleAdminOut, status_code=201, summary="Add a flash sale"
)
async def add_sale(
    body: FlashSaleIn, staff: Annotated[Staff, may("growth", "edit")], service: Service
) -> FlashSaleAdminOut:
    return await service.save_sale(body, staff)


@router.put(
    "/flash-sales/{sale_id}",
    response_model=FlashSaleAdminOut,
    summary="Change a flash sale and its items",
)
async def change_sale(
    sale_id: uuid.UUID,
    body: FlashSaleIn,
    staff: Annotated[Staff, may("growth", "edit")],
    service: Service,
) -> FlashSaleAdminOut:
    return await service.save_sale(body, staff, sale_id)


@router.delete("/flash-sales/{sale_id}", status_code=204, summary="Switch a flash sale off")
async def stop_sale(
    sale_id: uuid.UUID, staff: Annotated[Staff, may("growth", "edit")], service: Service
) -> Response:
    await service.stop_sale(sale_id, staff)
    return Response(status_code=204)


@router.get("/coupons", response_model=list[CouponAdminOut], summary="Vouchers")
async def coupons(staff: Annotated[Staff, may("growth")], service: Service) -> list[CouponAdminOut]:
    return await service.coupons()


@router.post("/coupons", response_model=CouponAdminOut, status_code=201, summary="Add a voucher")
async def add_coupon(
    body: CouponIn, staff: Annotated[Staff, may("growth", "edit")], service: Service
) -> CouponAdminOut:
    return await service.save_coupon(body, staff)


@router.put("/coupons/{coupon_id}", response_model=CouponAdminOut, summary="Change a voucher")
async def change_coupon(
    coupon_id: uuid.UUID,
    body: CouponIn,
    staff: Annotated[Staff, may("growth", "edit")],
    service: Service,
) -> CouponAdminOut:
    return await service.save_coupon(body, staff, coupon_id)


@router.delete("/coupons/{coupon_id}", status_code=204, summary="Switch a voucher off")
async def stop_coupon(
    coupon_id: uuid.UUID, staff: Annotated[Staff, may("growth", "edit")], service: Service
) -> Response:
    await service.stop_coupon(coupon_id, staff)
    return Response(status_code=204)
