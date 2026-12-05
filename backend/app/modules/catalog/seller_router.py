"""HTTP endpoints of a shop's products and stock: read the request, call the service, return.

Phase: 5

Who can call: a member of a shop with the "products" permission (checked by the service). Another
shop's product or variant answers 404.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import SellerCtx
from app.core.pagination import CursorPage
from app.core.rate_limit import limit
from app.modules.catalog.dependencies import get_seller_catalog
from app.modules.catalog.seller_schemas import (
    ImageAccepted,
    ImageOrderIn,
    InventoryItem,
    InventoryUpdateIn,
    ProductStatus,
    SellerImageIn,
    SellerProductIn,
    SellerProductOut,
    SellerProductSummary,
    SellerProductUpdateIn,
    SellerVariantIn,
    SellerVariantUpdateIn,
)
from app.modules.catalog.seller_service import SellerCatalogService

router = APIRouter()


Service = Annotated[SellerCatalogService, Depends(get_seller_catalog)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get(
    "/products",
    response_model=CursorPage[SellerProductSummary],
    summary="My products, newest first",
)
async def list_products(
    ctx: SellerCtx,
    service: Service,
    status: ProductStatus | None = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[SellerProductSummary]:
    return await service.list_products(ctx, status, cursor, limit)


@router.post(
    "/products",
    response_model=SellerProductOut,
    status_code=201,
    summary="Add a product (a draft)",
)
async def create_product(
    body: SellerProductIn, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    await limit(f"seller-products:{ctx.seller_id}", 200, 60 * 60)
    return await service.create_product(ctx, body)


@router.get("/products/{product_id}", response_model=SellerProductOut, summary="One of my products")
async def get_product(product_id: uuid.UUID, ctx: SellerCtx, service: Service) -> SellerProductOut:
    return await service.get_product(ctx, product_id)


@router.patch("/products/{product_id}", response_model=SellerProductOut, summary="Change a product")
async def update_product(
    product_id: uuid.UUID, body: SellerProductUpdateIn, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.update_product(ctx, product_id, body)


@router.delete("/products/{product_id}", status_code=204, summary="Remove a product")
async def delete_product(product_id: uuid.UUID, ctx: SellerCtx, service: Service) -> Response:
    await service.delete_product(ctx, product_id)
    return Response(status_code=204)


@router.post(
    "/products/{product_id}/submit",
    response_model=SellerProductOut,
    summary="Send a product for review (the shop must be approved)",
)
async def submit_product(
    product_id: uuid.UUID, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.submit(ctx, product_id)


@router.post(
    "/products/{product_id}/variants",
    response_model=SellerProductOut,
    status_code=201,
    summary="Add a variant",
)
async def add_variant(
    product_id: uuid.UUID, body: SellerVariantIn, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.add_variant(ctx, product_id, body)


@router.patch(
    "/products/{product_id}/variants/{variant_id}",
    response_model=SellerProductOut,
    summary="Change a variant (stock is changed in the inventory)",
)
async def update_variant(
    product_id: uuid.UUID,
    variant_id: uuid.UUID,
    body: SellerVariantUpdateIn,
    ctx: SellerCtx,
    service: Service,
) -> SellerProductOut:
    return await service.update_variant(ctx, product_id, variant_id, body)


@router.delete(
    "/products/{product_id}/variants/{variant_id}",
    response_model=SellerProductOut,
    summary="Switch a variant off",
)
async def remove_variant(
    product_id: uuid.UUID, variant_id: uuid.UUID, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.remove_variant(ctx, product_id, variant_id)


@router.post(
    "/products/{product_id}/images",
    response_model=ImageAccepted,
    status_code=202,
    summary="Attach an uploaded picture",
)
async def add_image(
    product_id: uuid.UUID, body: SellerImageIn, ctx: SellerCtx, service: Service
) -> ImageAccepted:
    await service.add_image(ctx, product_id, body)
    return ImageAccepted()


@router.put(
    "/products/{product_id}/images/order",
    response_model=SellerProductOut,
    summary="Put the pictures in order (the first is the cover)",
)
async def order_images(
    product_id: uuid.UUID, body: ImageOrderIn, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.order_images(ctx, product_id, body.image_ids)


@router.delete(
    "/products/{product_id}/images/{image_id}",
    response_model=SellerProductOut,
    summary="Remove a picture",
)
async def remove_image(
    product_id: uuid.UUID, image_id: uuid.UUID, ctx: SellerCtx, service: Service
) -> SellerProductOut:
    return await service.remove_image(ctx, product_id, image_id)


@router.get(
    "/inventory",
    response_model=CursorPage[InventoryItem],
    summary="My stock, running low first",
)
async def inventory(
    ctx: SellerCtx, service: Service, cursor: str | None = None, limit: Limit = 20
) -> CursorPage[InventoryItem]:
    return await service.inventory(ctx, cursor, limit)


@router.patch(
    "/inventory/{variant_id}", response_model=InventoryItem, summary="Set the stock of a variant"
)
async def set_stock(
    variant_id: uuid.UUID, body: InventoryUpdateIn, ctx: SellerCtx, service: Service
) -> InventoryItem:
    return await service.set_stock(ctx, variant_id, body.stock, body.reason)
