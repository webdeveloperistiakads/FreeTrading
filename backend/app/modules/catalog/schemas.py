"""Pydantic request and response models for catalog.

Phase: 3

Money is always integer poisha (`*_poisha`) with a ready to show text next to it (`*_display`).
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.sellers.schemas import SellerSummary

ProductSort = Literal["popular", "newest", "price_asc", "price_desc", "rating"]


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- categories and brands
class CategoryOut(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    slug: str
    icon_key: str | None
    image_url: str | None
    tint: str
    show_in_nav: bool
    sort_order: int
    product_count: int = 0
    children: list["CategoryOut"] = []


class Crumb(BaseModel):
    name: str
    slug: str


class BrandOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    logo_url: str | None = None
    product_count: int = 0


class PriceRange(BaseModel):
    min_poisha: int
    max_poisha: int


class CategoryFilters(BaseModel):
    """What can be filtered on this category page."""

    price_range: PriceRange
    brands: list[BrandOut]
    ratings: list[int]


class CategoryDetailOut(BaseModel):
    category: CategoryOut
    breadcrumbs: list[Crumb]
    filters: CategoryFilters


# --------------------------------------------------------------------------- products
class FlashInfo(BaseModel):
    sale_price_poisha: int
    sale_price_display: str
    sold: int
    left: int
    max_per_order: int


class ProductCard(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    category_slug: str
    category_name: str
    subcategory: str | None = None
    seller_slug: str
    seller_name: str
    brand: str | None = None
    price_poisha: int
    price_display: str
    compare_at_price_poisha: int | None = None
    compare_at_display: str | None = None
    discount_percent: int = 0
    rating_avg: float
    rating_count: int
    sold_count: int
    return_days: int
    cod: bool
    tint: str
    is_medicine: bool
    needs_prescription: bool
    in_stock: bool
    # What "Add to cart" adds when the shopper has not picked a variant.
    default_variant_id: uuid.UUID | None = None
    image_url: str | None = None
    image_urls: list[str] = []
    flash: FlashInfo | None = None
    created_at: datetime


class VariantOut(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    swatch: str | None
    price_poisha: int
    price_display: str
    compare_at_price_poisha: int | None
    compare_at_display: str | None
    stock_available: int
    in_stock: bool
    weight_grams: int
    image_url: str | None = None
    flash: FlashInfo | None = None


class ImageOut(BaseModel):
    id: uuid.UUID
    variant_id: uuid.UUID | None
    url: str
    thumb_url: str
    large_url: str
    alt: str
    width: int | None
    height: int | None


class AttributeOut(BaseModel):
    name: str
    value: str


class DeliveryEstimate(BaseModel):
    fee_poisha: int
    fee_display: str
    eta: str


class DeliveryEstimates(BaseModel):
    inside_dhaka: DeliveryEstimate
    outside_dhaka: DeliveryEstimate


class ProductDetail(ProductCard):
    description_html: str
    about: list[str]
    variants: list[VariantOut]
    images: list[ImageOut]
    attributes: list[AttributeOut]
    seller: SellerSummary
    delivery: DeliveryEstimates


# --------------------------------------------------------------------------- writes used by services and later admin/seller APIs
class VariantIn(BaseModel):
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    price_poisha: int = Field(gt=0)
    compare_at_price_poisha: int | None = Field(default=None, gt=0)
    stock: int = Field(default=0, ge=0)
    weight_grams: int = Field(default=0, ge=0)
    swatch: str | None = None


class ProductIn(BaseModel):
    seller_id: uuid.UUID
    category_id: uuid.UUID
    brand_id: uuid.UUID | None = None
    name: str = Field(min_length=2, max_length=255)
    slug: str | None = None
    description: str = ""
    is_medicine: bool = False
    needs_prescription: bool = False
    return_days: int = 7
    cod: bool = True
    tint: str = "sand"
    variants: list[VariantIn] = Field(min_length=1)
    attributes: list[AttributeOut] = []


# --------------------------------------------------------------------------- uploads
class UploadUrlIn(BaseModel):
    content_type: Literal["image/jpeg", "image/png", "image/webp"]
    size_bytes: int = Field(gt=0)


class UploadUrlOut(BaseModel):
    upload_url: str
    key: str
    method: Literal["PUT"] = "PUT"
    headers: dict[str, str]
    expires_in_seconds: int
    max_bytes: int


class UploadConfirmIn(BaseModel):
    key: str = Field(min_length=10, max_length=255)
    product_id: uuid.UUID | None = None
    variant_id: uuid.UUID | None = None
    alt: str = Field(default="", max_length=255)


class UploadConfirmOut(BaseModel):
    key: str
    status: Literal["processing"] = "processing"
    # What the processed files will be called: <base>-320.webp, <base>-800.webp, <base>-1600.webp.
    base_key: str
    main_key: str


class SellableVariant(BaseModel):
    """What cart and checkout need to know about one variant, read at this moment."""

    variant_id: uuid.UUID
    product_id: uuid.UUID
    seller_id: uuid.UUID
    product_name: str
    product_slug: str
    variant_name: str
    sku: str
    image_key: str | None
    image_url: str | None
    price_poisha: int
    compare_at_price_poisha: int | None
    available: int
    # False when the variant, the product or the shop is switched off or removed.
    active: bool
    needs_prescription: bool
    return_days: int


class CategoryAdminIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    parent_id: uuid.UUID | None = None
    icon_key: str | None = Field(default=None, max_length=60)
    image_key: str | None = Field(default=None, max_length=255, pattern=r"^images/[\w./-]+$")
    tint: str = Field(default="sand", max_length=20)
    show_in_nav: bool = False
    sort_order: int = Field(default=0, ge=0, le=10_000)
    is_active: bool = True


class CategoryAdminOut(CategoryAdminIn):
    id: uuid.UUID
    product_count: int


class BrandAdminIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    logo_key: str | None = Field(default=None, max_length=255, pattern=r"^images/[\w./-]+$")


class BrandAdminOut(BrandAdminIn):
    id: uuid.UUID
    product_count: int


class ProductReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class AdminProductRow(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    seller_id: uuid.UUID
    shop_name: str
    price_poisha: int
    price_display: str
    image_url: str | None
    updated_at: datetime


class ProductRef(BaseModel):
    id: uuid.UUID
    seller_id: uuid.UUID
    name: str
    slug: str
