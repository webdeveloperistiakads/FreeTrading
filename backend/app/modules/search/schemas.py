"""Pydantic request and response models for search.

Phase: 3
"""

import uuid
from typing import Literal

from pydantic import BaseModel

SearchSort = Literal["relevance", "popular", "newest", "price_asc", "price_desc", "rating"]


class SearchHit(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    brand: str | None
    category_slug: str
    category_name: str
    subcategory: str | None
    seller_slug: str
    seller_name: str
    price_poisha: int
    price_display: str
    compare_at_price_poisha: int | None
    compare_at_display: str | None
    discount_percent: int
    rating_avg: float
    rating_count: int
    sold_count: int
    in_stock: bool
    default_variant_id: uuid.UUID | None = None
    is_medicine: bool
    needs_prescription: bool
    image_url: str | None
    image_urls: list[str]
    tint: str
    return_days: int
    cod: bool


class SearchPage(BaseModel):
    items: list[SearchHit]
    total: int
    page: int
    pages: int
    query: str


class SuggestProduct(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    image_url: str | None
    price_poisha: int
    price_display: str


class SuggestLink(BaseModel):
    name: str
    slug: str


class SuggestOut(BaseModel):
    """At most 8 entries in total: products first, then categories, then brands."""

    products: list[SuggestProduct]
    categories: list[SuggestLink]
    brands: list[SuggestLink]
