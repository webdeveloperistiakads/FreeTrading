"""HTTP endpoints only for engagement: read request, call service, return schema.

Phase: 7

  /wishlist                       the logged in person's saved products
  /products/{id}/reviews          public to read; delivered buyers write
  /products/{id}/questions        public to read; logged in people ask
  /reviews/...                    my reviews, photos, "helpful"
  /seller/reviews, /seller/questions
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUserDep, SellerCtx
from app.core.pagination import CursorPage
from app.core.rate_limit import limit
from app.modules.catalog.schemas import UploadUrlIn, UploadUrlOut
from app.modules.engagement.dependencies import EngagementSvc
from app.modules.engagement.schemas import (
    HelpfulOut,
    MyReviewOut,
    PhotoDone,
    PhotoKeyIn,
    QuestionIn,
    QuestionOut,
    ReplyIn,
    ReviewableItem,
    ReviewIn,
    ReviewOut,
    ReviewPage,
    ReviewSort,
    ShopQuestionOut,
    WishlistIn,
    WishlistOut,
)

router = APIRouter()
seller_router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

Size = Annotated[int, Query(alias="limit", ge=1, le=100)]


@router.get("/wishlist", response_model=WishlistOut, summary="My wishlist")
async def wishlist(user: CurrentUserDep, service: EngagementSvc) -> WishlistOut:
    return await service.wishlist(user.id)


@router.post("/wishlist", response_model=WishlistOut, summary="Save a product")
async def save(body: WishlistIn, user: CurrentUserDep, service: EngagementSvc) -> WishlistOut:
    return await service.save(user.id, body.product_id)


@router.delete("/wishlist/{product_id}", response_model=WishlistOut, summary="Remove a product")
async def unsave(
    product_id: uuid.UUID, user: CurrentUserDep, service: EngagementSvc
) -> WishlistOut:
    return await service.unsave(user.id, product_id)


@router.get(
    "/products/{product_id}/reviews",
    response_model=ReviewPage,
    summary="Reviews of a product with the star counts",
)
async def product_reviews(
    product_id: uuid.UUID,
    service: EngagementSvc,
    sort: ReviewSort = "newest",
    with_photos: bool = False,
    cursor: str | None = None,
    size: Size = 20,
) -> ReviewPage:
    return await service.product_reviews(product_id, sort, with_photos, cursor, size)


@router.post(
    "/products/{product_id}/reviews",
    response_model=ReviewOut,
    status_code=201,
    summary="Review a delivered purchase (once per order item)",
)
async def add_review(
    product_id: uuid.UUID, body: ReviewIn, user: CurrentUserDep, service: EngagementSvc
) -> ReviewOut:
    await limit(f"review:{user.id}", 20, 60 * 60)
    return await service.add_review(user.id, product_id, body)


@router.get(
    "/reviews/reviewable",
    response_model=list[ReviewableItem],
    summary="Delivered items I have not reviewed",
)
async def reviewable(user: CurrentUserDep, service: EngagementSvc) -> list[ReviewableItem]:
    return await service.reviewable(user.id)


@router.get("/reviews/mine", response_model=CursorPage[MyReviewOut], summary="My reviews")
async def mine(
    user: CurrentUserDep, service: EngagementSvc, cursor: str | None = None, size: Size = 20
) -> CursorPage[MyReviewOut]:
    return await service.mine(user.id, cursor, size)


@router.post(
    "/reviews/upload-url", response_model=UploadUrlOut, summary="A signed link for a review photo"
)
async def photo_url(
    body: UploadUrlIn, user: CurrentUserDep, service: EngagementSvc
) -> UploadUrlOut:
    await limit(f"review-upload:{user.id}", 30, 60 * 60)
    return await service.photo_upload_url(user.id, body.content_type, body.size_bytes)


@router.post(
    "/reviews/photos", response_model=PhotoDone, status_code=202, summary="The photo is uploaded"
)
async def photo_done(body: PhotoKeyIn, user: CurrentUserDep, service: EngagementSvc) -> PhotoDone:
    return PhotoDone(photo_key=await service.prepare_photo(user.id, body.key))


@router.post(
    "/reviews/{review_id}/helpful", response_model=HelpfulOut, summary="This review helped me"
)
async def helpful(review_id: uuid.UUID, user: CurrentUserDep, service: EngagementSvc) -> HelpfulOut:
    return await service.helpful(user.id, review_id)


@router.get(
    "/products/{product_id}/questions",
    response_model=CursorPage[QuestionOut],
    summary="Questions about a product",
)
async def product_questions(
    product_id: uuid.UUID, service: EngagementSvc, cursor: str | None = None, size: Size = 20
) -> CursorPage[QuestionOut]:
    return await service.product_questions(product_id, cursor, size)


@router.post(
    "/products/{product_id}/questions",
    response_model=QuestionOut,
    status_code=201,
    summary="Ask the shop a question",
)
async def ask(
    product_id: uuid.UUID, body: QuestionIn, user: CurrentUserDep, service: EngagementSvc
) -> QuestionOut:
    await limit(f"question:{user.id}", 10, 60 * 60)
    return await service.ask(user.id, product_id, body.body)


@seller_router.get(
    "/reviews", response_model=CursorPage[MyReviewOut], summary="Reviews of my products"
)
async def shop_reviews(
    ctx: SellerCtx,
    service: EngagementSvc,
    unanswered: bool = False,
    cursor: str | None = None,
    size: Size = 20,
) -> CursorPage[MyReviewOut]:
    return await service.shop_reviews(ctx, unanswered, cursor, size)


@seller_router.post(
    "/reviews/{review_id}/reply", response_model=MyReviewOut, summary="Reply to a review (once)"
)
async def reply(
    review_id: uuid.UUID, body: ReplyIn, ctx: SellerCtx, service: EngagementSvc
) -> MyReviewOut:
    return await service.reply(ctx, review_id, body.text)


@seller_router.get(
    "/questions",
    response_model=CursorPage[ShopQuestionOut],
    summary="Questions about my products",
)
async def shop_questions(
    ctx: SellerCtx,
    service: EngagementSvc,
    unanswered: bool = False,
    cursor: str | None = None,
    size: Size = 20,
) -> CursorPage[ShopQuestionOut]:
    return await service.shop_questions(ctx, unanswered, cursor, size)


@seller_router.post(
    "/questions/{question_id}/answer",
    response_model=ShopQuestionOut,
    summary="Answer a question",
)
async def answer(
    question_id: uuid.UUID, body: ReplyIn, ctx: SellerCtx, service: EngagementSvc
) -> ShopQuestionOut:
    return await service.answer(ctx, question_id, body.text)
