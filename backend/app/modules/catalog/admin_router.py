"""Admin: product moderation, categories and brands. Admins only.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.catalog.dependencies import CatalogAdmin
from app.modules.catalog.schemas import (
    AdminProductRow,
    BrandAdminIn,
    BrandAdminOut,
    CategoryAdminIn,
    CategoryAdminOut,
    ProductReasonIn,
)
from app.modules.catalog.seller_schemas import ProductStatus, SellerProductOut

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.

Limit = Annotated[int, Query(ge=1, le=100)]


@router.get(
    "/products",
    response_model=CursorPage[AdminProductRow],
    summary="Products by status (the review queue by default), waiting longest first",
)
async def products(
    staff: Annotated[Staff, may("catalogue")],
    service: CatalogAdmin,
    status: ProductStatus | None = "pending_review",
    q: Annotated[str | None, Query(max_length=80)] = None,
    cursor: str | None = None,
    limit: Limit = 20,
) -> CursorPage[AdminProductRow]:
    return await service.products(status, q, cursor, limit)


@router.get(
    "/products/{product_id}", response_model=SellerProductOut, summary="One product to review"
)
async def product(
    product_id: uuid.UUID, staff: Annotated[Staff, may("catalogue")], service: CatalogAdmin
) -> SellerProductOut:
    return await service.product(product_id)


@router.post(
    "/products/{product_id}/approve", response_model=SellerProductOut, summary="Put it on sale"
)
async def approve(
    product_id: uuid.UUID,
    staff: Annotated[Staff, may("catalogue", "approve")],
    service: CatalogAdmin,
) -> SellerProductOut:
    return await service.decide(product_id, "active", staff)


@router.post(
    "/products/{product_id}/reject",
    response_model=SellerProductOut,
    summary="Send it back, with the reason",
)
async def reject(
    product_id: uuid.UUID,
    body: ProductReasonIn,
    staff: Annotated[Staff, may("catalogue", "approve")],
    service: CatalogAdmin,
) -> SellerProductOut:
    return await service.decide(product_id, "rejected", staff, body.reason)


@router.post(
    "/products/{product_id}/archive", response_model=SellerProductOut, summary="Take it off sale"
)
async def archive(
    product_id: uuid.UUID,
    staff: Annotated[Staff, may("catalogue", "approve")],
    service: CatalogAdmin,
) -> SellerProductOut:
    return await service.decide(product_id, "archived", staff)


@router.get(
    "/categories", response_model=list[CategoryAdminOut], summary="Every category, hidden ones too"
)
async def categories(
    staff: Annotated[Staff, may("catalogue")], service: CatalogAdmin
) -> list[CategoryAdminOut]:
    return await service.categories()


@router.post(
    "/categories", response_model=CategoryAdminOut, status_code=201, summary="Add a category"
)
async def add_category(
    body: CategoryAdminIn, staff: Annotated[Staff, may("catalogue", "edit")], service: CatalogAdmin
) -> CategoryAdminOut:
    return await service.save_category(body, staff)


@router.put(
    "/categories/{category_id}", response_model=CategoryAdminOut, summary="Change a category"
)
async def change_category(
    category_id: uuid.UUID,
    body: CategoryAdminIn,
    staff: Annotated[Staff, may("catalogue", "edit")],
    service: CatalogAdmin,
) -> CategoryAdminOut:
    return await service.save_category(body, staff, category_id)


@router.delete("/categories/{category_id}", status_code=204, summary="Hide an empty category")
async def remove_category(
    category_id: uuid.UUID, staff: Annotated[Staff, may("catalogue", "edit")], service: CatalogAdmin
) -> Response:
    await service.remove_category(category_id, staff)
    return Response(status_code=204)


@router.get("/brands", response_model=list[BrandAdminOut], summary="Brands")
async def brands(
    staff: Annotated[Staff, may("catalogue")], service: CatalogAdmin
) -> list[BrandAdminOut]:
    return await service.brands()


@router.post("/brands", response_model=BrandAdminOut, status_code=201, summary="Add a brand")
async def add_brand(
    body: BrandAdminIn, staff: Annotated[Staff, may("catalogue", "edit")], service: CatalogAdmin
) -> BrandAdminOut:
    return await service.save_brand(body, staff)


@router.put("/brands/{brand_id}", response_model=BrandAdminOut, summary="Change a brand")
async def change_brand(
    brand_id: uuid.UUID,
    body: BrandAdminIn,
    staff: Annotated[Staff, may("catalogue", "edit")],
    service: CatalogAdmin,
) -> BrandAdminOut:
    return await service.save_brand(body, staff, brand_id)


@router.delete("/brands/{brand_id}", status_code=204, summary="Remove an unused brand")
async def remove_brand(
    brand_id: uuid.UUID, staff: Annotated[Staff, may("catalogue", "edit")], service: CatalogAdmin
) -> Response:
    await service.remove_brand(brand_id, staff)
    return Response(status_code=204)
