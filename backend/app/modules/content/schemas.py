"""Pydantic request and response models for content.

Phase: 3
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.modules.catalog.schemas import CategoryOut, ProductCard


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
