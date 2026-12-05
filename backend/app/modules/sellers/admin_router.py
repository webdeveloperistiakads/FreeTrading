"""Admin: shops, their documents, payout accounts, commission, and the subscription plans.

All for admins only.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.sellers.dependencies import PlansSvc, SellerAdmin
from app.modules.sellers.schemas import (
    AdminShopDetail,
    AdminShopRow,
    CommissionIn,
    PlanIn,
    PlanOut,
    ReasonIn,
    ShopStatus,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("/sellers", response_model=CursorPage[AdminShopRow], summary="Shops, newest first")
async def list_shops(
    staff: Annotated[Staff, may("sellers")],
    service: SellerAdmin,
    status: ShopStatus | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[AdminShopRow]:
    return await service.list_shops(status, q, cursor, limit)


@router.get(
    "/sellers/{seller_id}",
    response_model=AdminShopDetail,
    summary="One shop with its documents (5 minute links) and payout accounts",
)
async def shop_detail(
    seller_id: uuid.UUID, staff: Annotated[Staff, may("sellers")], service: SellerAdmin
) -> AdminShopDetail:
    return await service.detail(seller_id)


@router.post(
    "/sellers/{seller_id}/approve", response_model=AdminShopDetail, summary="Approve a shop"
)
async def approve(
    seller_id: uuid.UUID, staff: Annotated[Staff, may("sellers", "approve")], service: SellerAdmin
) -> AdminShopDetail:
    return await service.decide(seller_id, "approve", staff)


@router.post(
    "/sellers/{seller_id}/reject", response_model=AdminShopDetail, summary="Reject, with the reason"
)
async def reject(
    seller_id: uuid.UUID,
    body: ReasonIn,
    staff: Annotated[Staff, may("sellers", "approve")],
    service: SellerAdmin,
) -> AdminShopDetail:
    return await service.decide(seller_id, "reject", staff, body.reason)


@router.post(
    "/sellers/{seller_id}/suspend",
    response_model=AdminShopDetail,
    summary="Suspend, with the reason",
)
async def suspend(
    seller_id: uuid.UUID,
    body: ReasonIn,
    staff: Annotated[Staff, may("sellers", "approve", step_up=True)],
    service: SellerAdmin,
) -> AdminShopDetail:
    return await service.decide(seller_id, "suspend", staff, body.reason)


@router.post(
    "/sellers/{seller_id}/reactivate",
    response_model=AdminShopDetail,
    summary="Open a suspended shop again",
)
async def reactivate(
    seller_id: uuid.UUID,
    staff: Annotated[Staff, may("sellers", "approve", step_up=True)],
    service: SellerAdmin,
) -> AdminShopDetail:
    return await service.decide(seller_id, "reactivate", staff)


@router.post(
    "/sellers/{seller_id}/payout-accounts/{account_id}/verify",
    response_model=AdminShopDetail,
    summary="Mark a payout account as checked (payouts only go to checked accounts)",
)
async def verify_account(
    seller_id: uuid.UUID,
    account_id: uuid.UUID,
    staff: Annotated[Staff, may("sellers", "approve")],
    service: SellerAdmin,
) -> AdminShopDetail:
    return await service.verify_payout_account(seller_id, account_id, staff)


@router.put(
    "/sellers/{seller_id}/commission",
    response_model=AdminShopDetail,
    summary="Set the shop's own commission (null: plan or default)",
)
async def set_commission(
    seller_id: uuid.UUID,
    body: CommissionIn,
    staff: Annotated[Staff, may("payouts", "approve")],
    service: SellerAdmin,
) -> AdminShopDetail:
    return await service.set_commission(seller_id, body.commission_bps, staff)


@router.get("/plans", response_model=list[PlanOut], summary="All plans")
async def list_plans(staff: Annotated[Staff, may("sellers")], service: PlansSvc) -> list[PlanOut]:
    return await service.all_plans()


@router.post("/plans", response_model=PlanOut, status_code=201, summary="Add a plan")
async def add_plan(
    body: PlanIn, staff: Annotated[Staff, may("payouts", "approve")], service: PlansSvc
) -> PlanOut:
    return await service.save_plan(body, staff)


@router.put("/plans/{plan_id}", response_model=PlanOut, summary="Change a plan")
async def change_plan(
    plan_id: uuid.UUID,
    body: PlanIn,
    staff: Annotated[Staff, may("payouts", "approve")],
    service: PlansSvc,
) -> PlanOut:
    return await service.save_plan(body, staff, plan_id)


@router.delete("/plans/{plan_id}", status_code=204, summary="Switch a plan off")
async def retire_plan(
    plan_id: uuid.UUID, staff: Annotated[Staff, may("payouts", "approve")], service: PlansSvc
) -> Response:
    await service.retire_plan(plan_id, staff)
    return Response(status_code=204)
