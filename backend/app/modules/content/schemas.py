"""Pydantic request and response models for content.

Phase: 3
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from app.modules.catalog.schemas import CategoryOut, ProductCard


class SiteInfoOut(BaseModel):
    """Who runs the site. An empty text means: do not show that line."""

    name: str
    legal_name: str
    address: str
    hotline: str
    whatsapp: str
    support_email: str
    seller_email: str
    privacy_email: str
    dbid: str
    trade_licence: str
    tin: str
    bin: str  # empty unless VAT is on
    vat_enabled: bool
    vat_rate_bps: int
    website: str
    # the commission of a new order (1000 = 10 percent) and whether paid plans exist
    commission_rate_bps: int
    plans_enabled: bool
    # what checkout charges; shown before an address is chosen
    delivery_inside_poisha: int
    delivery_outside_poisha: int
    # empty while online payments are switched off: cash on delivery only
    online_payment_methods: list[Literal["bkash", "nagad"]] = []


class PageOut(BaseModel):
    slug: str
    title: str
    body: dict[str, Any]
    updated_at: datetime


class BannerOut(BaseModel):
    id: uuid.UUID
    placement: str
    title: str
    subtitle: str | None
    link: str | None
    image_url: str | None
    extra: dict[str, Any]
    sort_order: int


class FlashSaleCurrent(BaseModel):
    id: uuid.UUID
    title: str
    starts_at: datetime
    ends_at: datetime
    up_to_percent: int
    products: list[ProductCard]


class HomeSectionOut(BaseModel):
    id: uuid.UUID
    type: str
    title: str
    products: list[ProductCard]


class HomeOut(BaseModel):
    """Everything the home page needs in one answer."""

    hero_banners: list[BannerOut]
    strip_banners: list[BannerOut]
    flash_sale: FlashSaleCurrent | None
    categories: list[CategoryOut]
    sections: list[HomeSectionOut]


# a page of this site, or a full https address
Link = Annotated[str, StringConstraints(max_length=500, pattern=r"^(/|/[^/\s]\S*|https://\S+)$")]


class BannerIn(BaseModel):
    placement: Literal["home_hero", "home_strip", "category_top"]
    title: str = Field(min_length=2, max_length=255)
    subtitle: str | None = Field(default=None, max_length=500)
    link: Link | None = None
    image_key: str | None = Field(default=None, max_length=255, pattern=r"^images/[\w./-]+$")
    extra: dict[str, Any] = Field(default_factory=dict)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    sort_order: int = Field(default=0, ge=0, le=10_000)
    is_active: bool = True


class BannerAdminOut(BannerIn):
    id: uuid.UUID
    image_url: str | None


class SectionIn(BaseModel):
    type: Literal["best_sellers", "new_arrivals", "category"]
    title: str = Field(min_length=2, max_length=120)
    # "category" sections need {"category": "<slug>"}; every type may set {"limit": 1..24}.
    category: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=12, ge=1, le=24)
    sort_order: int = Field(default=0, ge=0, le=10_000)
    is_active: bool = True


class SectionAdminOut(SectionIn):
    id: uuid.UUID


class PageSummary(BaseModel):
    slug: str
    title: str
    updated_at: datetime


class PageEditIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    body: dict[str, Any]
