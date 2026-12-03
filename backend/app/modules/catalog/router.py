"""HTTP endpoints only for catalog: read request, call service, return schema.

Phase: 3

Public (no login): categories, products, brands. Uploads: sellers and admins.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.api.deps import Access, CurrentUserDep
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.pagination import CursorPage
from app.core.permissions import Role
from app.core.staff_permissions import Level
from app.core.storage_urls import verify_local_download, verify_local_upload
from app.integrations.storage import get_storage
from app.modules.auth.exceptions import Forbidden
from app.modules.catalog.dependencies import CatalogSvc
from app.modules.catalog.exceptions import InvalidImage
from app.modules.catalog.schemas import (
    BrandOut,
    CategoryDetailOut,
    CategoryOut,
    ProductCard,
    ProductDetail,
    ProductSort,
    UploadConfirmIn,
    UploadConfirmOut,
    UploadUrlIn,
    UploadUrlOut,
)
from app.modules.pharmacy.schemas import PRESCRIPTION_MAX_BYTES
from app.modules.sellers.service import KYC_MAX_BYTES

router = APIRouter()
uploads_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

_cache_header = "public, max-age=60"


def _public(response: Response) -> None:
    response.headers["Cache-Control"] = _cache_header


@router.get("/categories", response_model=list[CategoryOut], summary="The category tree")
async def list_categories(response: Response, service: CatalogSvc) -> list[CategoryOut]:
    _public(response)
    return await service.category_tree()


@router.get(
    "/categories/{slug}",
    response_model=CategoryDetailOut,
    summary="One category with breadcrumbs and filters",
)
async def get_category(slug: str, response: Response, service: CatalogSvc) -> CategoryDetailOut:
    _public(response)
    return await service.category_detail(slug)


@router.get("/products", response_model=CursorPage[ProductCard], summary="Browse products")
async def list_products(
    response: Response,
    service: CatalogSvc,
    category: Annotated[
        str | None, Query(description="Category slug (includes its sub-categories)")
    ] = None,
    brand: Annotated[str | None, Query(description="Brand slug")] = None,
    min_price: Annotated[int | None, Query(ge=0, description="Poisha")] = None,
    max_price: Annotated[int | None, Query(ge=0, description="Poisha")] = None,
    rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    seller: Annotated[str | None, Query(description="Seller slug")] = None,
    ids: Annotated[
        list[uuid.UUID] | None, Query(max_length=50, description="Only these products")
    ] = None,
    sort: ProductSort = "popular",
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[ProductCard]:
    _public(response)
    return await service.list_products(
        category=category,
        brand=brand,
        min_price_poisha=min_price,
        max_price_poisha=max_price,
        rating=rating,
        seller_slug=seller,
        ids=ids,
        sort=sort,
        cursor=cursor,
        limit=limit,
    )


@router.get("/products/{slug}", response_model=ProductDetail, summary="One product page")
async def get_product(slug: str, response: Response, service: CatalogSvc) -> ProductDetail:
    _public(response)
    return await service.get_product(slug)


@router.get(
    "/products/{product_id}/related", response_model=list[ProductCard], summary="Related products"
)
async def related_products(
    product_id: uuid.UUID,
    response: Response,
    service: CatalogSvc,
    limit: Annotated[int, Query(ge=1, le=24)] = 8,
) -> list[ProductCard]:
    _public(response)
    return await service.related_products(product_id, limit)


@router.get("/brands", response_model=list[BrandOut], summary="All brands")
async def list_brands(response: Response, service: CatalogSvc) -> list[BrandOut]:
    _public(response)
    return await service.list_brands()


# --------------------------------------------------------------------------- uploads
def _edits_pictures(access: Access) -> bool:
    return access is not None and (
        access.allows("catalogue", Level.EDIT) or access.allows("growth", Level.EDIT)
    )


async def _uploader(user: CurrentUserDep, access: Access) -> None:
    """A shop, or a member of staff who works on products or the storefront."""
    if not (user.has_role(Role.SELLER_OWNER, Role.SELLER_STAFF) or _edits_pictures(access)):
        raise Forbidden


SellerOrAdmin = Depends(_uploader)


@uploads_router.post(
    "/image-url", response_model=UploadUrlOut, summary="A signed link to PUT a picture to"
)
async def image_url(
    body: UploadUrlIn, user: CurrentUserDep, service: CatalogSvc, _: object = SellerOrAdmin
) -> UploadUrlOut:
    return await service.create_upload_url(user.id, body.content_type, body.size_bytes)


@uploads_router.post(
    "/confirm",
    response_model=UploadConfirmOut,
    status_code=202,
    summary="The picture is uploaded: process it",
)
async def confirm_upload(
    body: UploadConfirmIn,
    user: CurrentUserDep,
    service: CatalogSvc,
    access: Access,
    _: object = SellerOrAdmin,
) -> UploadConfirmOut:
    if body.product_id is not None and not _edits_pictures(access):
        raise Forbidden  # shops attach pictures through their own product screens (Phase 5)
    return await service.confirm_upload(
        user.id, body.key, product_id=body.product_id, variant_id=body.variant_id, alt=body.alt
    )


@uploads_router.put(
    "/dev-put/{key:path}",
    status_code=204,
    summary="Development only: receives a PUT upload when storage is local",
)
async def dev_put(key: str, request: Request, type: str, expires: int, sig: str) -> Response:
    if get_settings().STORAGE_BACKEND != "local":
        raise AppError("not_found", "Not Found", 404)
    if not verify_local_upload(key, type, expires, sig):
        raise AppError("invalid_signature", "This upload link is not valid or has expired.", 403)
    body = await request.body()
    # shop documents (private) may be 8 MB, prescriptions 10 MB, everything else 5 MB
    limit = get_settings().UPLOAD_MAX_BYTES
    if key.startswith("private/kyc/"):
        limit = KYC_MAX_BYTES
    elif key.startswith("private/prescriptions/"):
        limit = PRESCRIPTION_MAX_BYTES
    if len(body) > limit:
        raise InvalidImage(
            "file_too_large", f"The file is bigger than {limit // (1024 * 1024)} MB."
        )
    await get_storage().put(key, body, type)
    return Response(status_code=204)


@uploads_router.get(
    "/dev-media/{name}",
    response_class=Response,
    summary="Development only: serves an uploaded public picture when storage is local",
)
async def dev_media(
    name: Annotated[str, Path(pattern=r"^[0-9a-f]{32}-[0-9]{2,4}\.webp$")],
) -> Response:
    if get_settings().STORAGE_BACKEND != "local":
        raise AppError("not_found", "Not Found", 404)
    data = await get_storage().get(f"images/{name}")
    if data is None:
        raise AppError("not_found", "That picture does not exist.", 404)
    return Response(
        content=data,
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@uploads_router.get(
    "/dev-get/{key:path}",
    response_class=Response,
    summary="Development only: serves a private file through a signed link when storage is local",
)
async def dev_get(key: str, name: str, expires: int, sig: str) -> Response:
    if get_settings().STORAGE_BACKEND != "local":
        raise AppError("not_found", "Not Found", 404)
    if not verify_local_download(key, name, expires, sig):
        raise AppError("invalid_signature", "This download link is not valid or has expired.", 403)
    data = await get_storage().get(key)
    if data is None:
        raise AppError("not_found", "That file does not exist.", 404)
    safe = "".join(c for c in name if c.isalnum() or c in "-_.") or "file"
    return Response(
        content=data,
        media_type="application/pdf" if safe.endswith(".pdf") else "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{safe}"',
            "Cache-Control": "private, no-store",
        },
    )
