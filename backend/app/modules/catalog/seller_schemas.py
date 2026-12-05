"""Request and response models of a shop's own products and stock (/seller).

Phase: 5

Money is integer poisha (`*_poisha`) with a ready to show text next to it (`*_display`).
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.modules.catalog.schemas import AttributeOut

ProductStatus = Literal["draft", "pending_review", "active", "rejected", "archived"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]
VariantName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Price = Annotated[int, Field(gt=0, le=1_000_000_000)]
Tint = Literal["peach", "sky", "mint", "lavender", "sand", "pink"]


class SellerVariantIn(BaseModel):
    # Made for you when left out.
    sku: Sku | None = None
    name: VariantName = "Standard"
    price_poisha: Price
    compare_at_price_poisha: Price | None = None
    stock: int = Field(default=0, ge=0, le=1_000_000)
    weight_grams: int = Field(default=0, ge=0, le=100_000)
    swatch: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _compare(self) -> Self:
        if self.compare_at_price_poisha and self.compare_at_price_poisha <= self.price_poisha:
            raise ValueError("The old price must be higher than the price.")
        return self


class SellerVariantUpdateIn(BaseModel):
    sku: Sku | None = None
    name: VariantName | None = None
    price_poisha: Price | None = None
    compare_at_price_poisha: Price | None = None
    weight_grams: int | None = Field(default=None, ge=0, le=100_000)
    swatch: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None


class SellerProductIn(BaseModel):
    name: Name
    category_id: uuid.UUID
    brand_id: uuid.UUID | None = None
    description: str = Field(default="", max_length=20_000)
    needs_prescription: bool = False
    return_days: int = Field(default=7, ge=0, le=30)
    cod: bool = True
    tint: Tint = "sand"
    attributes: list[AttributeOut] = Field(default_factory=list, max_length=40)
    variants: list[SellerVariantIn] = Field(min_length=1, max_length=30)


class SellerProductUpdateIn(BaseModel):
    name: Name | None = None
    category_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=20_000)
    needs_prescription: bool | None = None
    return_days: int | None = Field(default=None, ge=0, le=30)
    cod: bool | None = None
    tint: Tint | None = None
    attributes: list[AttributeOut] | None = Field(default=None, max_length=40)


class SellerImageIn(BaseModel):
    # The key from POST /uploads/image-url, after the file was PUT there.
    key: str = Field(min_length=10, max_length=255)
    alt: str = Field(default="", max_length=255)
    variant_id: uuid.UUID | None = None


class SellerVariantOut(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    price_poisha: int
    price_display: str
    compare_at_price_poisha: int | None
    stock: int
    reserved: int
    available: int
    weight_grams: int
    swatch: str | None
    is_active: bool


class SellerImageOut(BaseModel):
    id: uuid.UUID
    variant_id: uuid.UUID | None
    url: str
    thumb_url: str
    alt: str


class SellerProductSummary(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    category_name: str = ""
    # The code of the first variant (a product with more variants has more codes in its detail).
    sku: str | None = None
    status: ProductStatus
    rejection_reason: str | None
    price_poisha: int
    price_display: str
    stock_available: int
    variant_count: int
    image_url: str | None
    created_at: datetime


class SellerProductOut(SellerProductSummary):
    category_id: uuid.UUID
    brand_id: uuid.UUID | None
    description: str
    is_medicine: bool
    needs_prescription: bool
    return_days: int
    cod: bool
    tint: str
    attributes: list[AttributeOut]
    variants: list[SellerVariantOut]
    images: list[SellerImageOut]


class ImageOrderIn(BaseModel):
    """Every picture of the product, in the order wanted. The first one is the cover."""

    image_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


class ImageAccepted(BaseModel):
    """The picture is being checked and resized; it appears on the product shortly."""

    status: Literal["processing"] = "processing"


class InventoryItem(BaseModel):
    variant_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_status: ProductStatus
    variant_name: str
    sku: str
    stock: int
    reserved: int
    available: int
    low: bool
    image_url: str | None


class InventoryUpdateIn(BaseModel):
    stock: int = Field(ge=0, le=1_000_000)
    reason: Literal["manual", "restock"] = "manual"
