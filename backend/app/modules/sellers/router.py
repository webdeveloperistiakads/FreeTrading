"""HTTP endpoints only for sellers: read request, call service, return schema.

Phase: 5

  /seller/register              any logged in person
  /seller/shop ...              a member of a shop (see api/deps.require_seller_member); the
                                service decides what staff may do
  /sellers (public router)      the shop cards of the storefront, no login
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import CurrentUserDep, SellerCtx
from app.core.pagination import CursorPage
from app.core.rate_limit import client_ip, limit
from app.modules.sellers.dependencies import PlansSvc, SellerAccounts, SellersSvc
from app.modules.sellers.schemas import (
    KycIn,
    KycOut,
    KycUploadUrlIn,
    KycUploadUrlOut,
    MemberIn,
    MemberOut,
    MyPlansOut,
    PayoutAccountIn,
    PayoutAccountOut,
    PlanOut,
    RegisterIn,
    SellerNotificationOut,
    SellerSummary,
    ShopOut,
    ShopUpdateIn,
)

router = APIRouter()
seller_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

plans_router = APIRouter()


@plans_router.get("", response_model=list[PlanOut], summary="The plans on offer (public)")
async def offered_plans(service: PlansSvc) -> list[PlanOut]:
    return await service.public_plans()


@seller_router.get("/plans", response_model=MyPlansOut, summary="Plans, mine, and my commission")
async def my_plans(ctx: SellerCtx, service: PlansSvc) -> MyPlansOut:
    return await service.my_plans(ctx)


@router.get("", response_model=CursorPage[SellerSummary], summary="Open shops (public cards)")
async def list_shops(
    service: SellersSvc,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[SellerSummary]:
    return await service.public_cards(cursor, limit)


@router.get("/{slug}", response_model=SellerSummary, summary="One open shop (public card)")
async def get_shop_card(slug: str, service: SellersSvc) -> SellerSummary:
    return await service.public_card(slug)


@seller_router.post(
    "/register",
    response_model=ShopOut,
    status_code=201,
    summary="Open a shop (you become its owner)",
)
async def register(body: RegisterIn, user: CurrentUserDep, service: SellerAccounts) -> ShopOut:
    await limit(f"seller-register:{user.id}", 5, 60 * 60)
    return await service.register(user, body)


@seller_router.get("/shop", response_model=ShopOut, summary="My shop and what I may do in it")
async def get_shop(ctx: SellerCtx, service: SellerAccounts) -> ShopOut:
    return await service.get_shop(ctx)


@seller_router.patch("/shop", response_model=ShopOut, summary="Change the shop profile (owner)")
async def update_shop(body: ShopUpdateIn, ctx: SellerCtx, service: SellerAccounts) -> ShopOut:
    return await service.update_shop(ctx, body)


@seller_router.get(
    "/notifications",
    response_model=list[SellerNotificationOut],
    summary="The newest messages to my shop",
)
async def notifications(ctx: SellerCtx, service: SellerAccounts) -> list[SellerNotificationOut]:
    return await service.list_notifications(ctx)


# --------------------------------------------------------------------------- KYC
@seller_router.get("/kyc", response_model=KycOut, summary="My documents (owner)")
async def get_kyc(ctx: SellerCtx, service: SellerAccounts) -> KycOut:
    return await service.get_kyc(ctx)


@seller_router.post(
    "/kyc/upload-url",
    response_model=KycUploadUrlOut,
    summary="A signed link to PUT a document to private storage",
)
async def kyc_upload_url(
    body: KycUploadUrlIn, ctx: SellerCtx, service: SellerAccounts
) -> KycUploadUrlOut:
    return await service.kyc_upload_url(ctx, body.content_type, body.size_bytes)


@seller_router.put("/kyc", response_model=KycOut, summary="Save numbers and uploaded files")
async def save_kyc(body: KycIn, ctx: SellerCtx, service: SellerAccounts) -> KycOut:
    return await service.save_kyc(ctx, body)


@seller_router.post("/kyc/submit", response_model=KycOut, summary="Send the documents for review")
async def submit_kyc(ctx: SellerCtx, service: SellerAccounts) -> KycOut:
    return await service.submit_kyc(ctx)


# --------------------------------------------------------------------------- payout accounts
@seller_router.get(
    "/payout-accounts", response_model=list[PayoutAccountOut], summary="Where we pay the shop"
)
async def list_payouts(ctx: SellerCtx, service: SellerAccounts) -> list[PayoutAccountOut]:
    return await service.list_payout_accounts(ctx)


@seller_router.post(
    "/payout-accounts",
    response_model=PayoutAccountOut,
    status_code=201,
    summary="Add a payout account",
)
async def add_payout(
    body: PayoutAccountIn, request: Request, ctx: SellerCtx, service: SellerAccounts
) -> PayoutAccountOut:
    return await service.add_payout_account(ctx, body, client_ip(request))


@seller_router.patch(
    "/payout-accounts/{account_id}",
    response_model=PayoutAccountOut,
    summary="Replace the details of a payout account",
)
async def update_payout(
    account_id: uuid.UUID,
    body: PayoutAccountIn,
    request: Request,
    ctx: SellerCtx,
    service: SellerAccounts,
) -> PayoutAccountOut:
    return await service.update_payout_account(ctx, account_id, body, client_ip(request))


@seller_router.delete(
    "/payout-accounts/{account_id}", status_code=204, summary="Remove a payout account"
)
async def delete_payout(
    account_id: uuid.UUID, request: Request, ctx: SellerCtx, service: SellerAccounts
) -> Response:
    await service.delete_payout_account(ctx, account_id, client_ip(request))
    return Response(status_code=204)


# --------------------------------------------------------------------------- team
@seller_router.get("/members", response_model=list[MemberOut], summary="The team (owner)")
async def list_members(ctx: SellerCtx, service: SellerAccounts) -> list[MemberOut]:
    return await service.list_members(ctx)


@seller_router.post(
    "/members",
    response_model=MemberOut,
    status_code=201,
    summary="Add a person with a Freya account as staff (owner)",
)
async def add_member(body: MemberIn, ctx: SellerCtx, service: SellerAccounts) -> MemberOut:
    await limit(f"seller-invite:{ctx.seller_id}", 20, 60 * 60)
    return await service.add_member(ctx, body)


@seller_router.delete("/members/{member_id}", status_code=204, summary="Remove a person (owner)")
async def remove_member(member_id: uuid.UUID, ctx: SellerCtx, service: SellerAccounts) -> Response:
    await service.remove_member(ctx, member_id)
    return Response(status_code=204)
