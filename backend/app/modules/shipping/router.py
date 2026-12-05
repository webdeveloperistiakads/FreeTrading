"""HTTP endpoints only for shipping: read request, call service, return schema.

Phase: 5

  /seller/orders/{number}/book-courier and /label: a member of the shop that owns the order.
"""

from fastapi import APIRouter, Response

from app.api.deps import SellerCtx
from app.api.downloads import pdf_download
from app.core.rate_limit import limit
from app.modules.shipping.dependencies import ShipmentsSvc
from app.modules.shipping.schemas import BookCourierIn, LabelLinkOut, ShipmentOut

router = APIRouter()
seller_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


@seller_router.post(
    "/orders/{number}/book-courier",
    response_model=ShipmentOut,
    status_code=202,
    summary="Ask a courier to pick the parcel up (done in the background)",
)
async def book_courier(
    number: str, body: BookCourierIn, ctx: SellerCtx, service: ShipmentsSvc
) -> ShipmentOut:
    await limit(f"book-courier:{ctx.seller_id}", 120, 10 * 60)
    return await service.book(ctx, number, body.courier, body.weight_grams, body.note)


@seller_router.get(
    "/orders/{number}/packing-slip",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
    summary="The packing slip PDF of one of my orders",
)
async def packing_slip(number: str, ctx: SellerCtx, service: ShipmentsSvc) -> Response:
    await limit(f"packing-slip:{ctx.seller_id}", 120, 10 * 60)
    name, pdf = await service.packing_slip(ctx, number)
    return pdf_download(name, pdf)


@seller_router.get(
    "/orders/{number}/label",
    response_model=LabelLinkOut,
    summary="A 5 minute link to the parcel label PDF",
)
async def label(number: str, ctx: SellerCtx, service: ShipmentsSvc) -> LabelLinkOut:
    return await service.label_link(ctx, number)
