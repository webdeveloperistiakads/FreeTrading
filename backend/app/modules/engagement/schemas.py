"""Pydantic request and response models for engagement.

Phase: 7
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.core.pagination import CursorPage
from app.modules.catalog.schemas import ProductCard

ReviewSort = Literal["newest", "helpful", "rating"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)
]
PictureKey = Annotated[str, StringConstraints(pattern=r"^images/[0-9a-f]{32}-800\.webp$")]


class WishlistIn(BaseModel):
    product_id: uuid.UUID


class WishlistOut(BaseModel):
    # Newest first. Products that are no longer sold are left out of `items`.
    product_ids: list[uuid.UUID]
    items: list[ProductCard]


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=120)
    body: str = Field(default="", max_length=2000)
    photo_keys: list[PictureKey] = Field(default_factory=list, max_length=5)
    # Which delivered item this is about; left out: the oldest one without a review.
    order_item_id: uuid.UUID | None = None


class ReviewOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    rating: int
    title: str
    body: str
    photo_urls: list[str]
    author: str
    verified_buyer: bool
    helpful_count: int
    seller_reply: str | None
    seller_replied_at: datetime | None
    created_at: datetime


class ReviewSummary(BaseModel):
    average: float
    count: int
    # How many reviews gave 1, 2, 3, 4 and 5 stars.
    stars: dict[int, int]


class ReviewPage(CursorPage[ReviewOut]):
    summary: ReviewSummary


class MyReviewOut(ReviewOut):
    product_name: str
    product_slug: str
    hidden: bool


class ReviewableItem(BaseModel):
    order_item_id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_slug: str
    variant_name: str
    image_url: str | None
    order_number: str
    delivered_at: datetime


class StaffReviewOut(MyReviewOut):
    shop_name: str
    hidden_reason: str | None


class ReplyIn(BaseModel):
    text: Text


class HideIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class HelpfulOut(BaseModel):
    helpful_count: int


class QuestionIn(BaseModel):
    body: QuestionText


class QuestionOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    body: str
    author: str
    answer: str | None
    answered_at: datetime | None
    created_at: datetime


class ShopQuestionOut(QuestionOut):
    product_name: str
    product_slug: str


class PhotoKeyIn(BaseModel):
    key: str = Field(min_length=10, max_length=255)


class PhotoDone(BaseModel):
    # Send this in photo_keys of the review.
    photo_key: str
