"""Business rules for engagement; the only place other modules may call.

Phase: 7

Reviews come only from people who received the product: one for each delivered order item. The
product's (and the shop's) stars are worked out again in the same transaction as every change.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.storage_urls import public_url
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.catalog.schemas import UploadUrlOut
from app.modules.catalog.service import CatalogService
from app.modules.engagement.exceptions import (
    AlreadyAnswered,
    AlreadyReplied,
    AlreadyReviewed,
    NotAVerifiedBuyer,
    OwnReview,
    QuestionNotFound,
    ReviewNotFound,
    WishlistFull,
)
from app.modules.engagement.models import Question, Review
from app.modules.engagement.repository import EngagementRepository
from app.modules.engagement.schemas import (
    HelpfulOut,
    MyReviewOut,
    QuestionOut,
    ReviewableItem,
    ReviewIn,
    ReviewOut,
    ReviewPage,
    ReviewSummary,
    ShopQuestionOut,
    StaffReviewOut,
    WishlistOut,
)
from app.modules.orders.service import OrdersService
from app.modules.sellers.schemas import SellerContext
from app.modules.sellers.service import SellerAccountsService, SellersService, require_permission
from app.modules.users.service import UsersService

WISHLIST_MAX = 100


def _after(cursor: str | None) -> tuple[datetime, uuid.UUID] | None:
    if not cursor:
        return None
    value, last_id = decode_keyset(cursor)
    return datetime.fromisoformat(value), uuid.UUID(last_id)


def _next(rows: list[Any], limit: int) -> str | None:
    if len(rows) <= limit:
        return None
    last = rows[limit - 1]
    return encode_keyset(last.created_at.isoformat(), str(last.id))


def short_name(name: str) -> str:
    """ "Rahim Uddin" -> "Rahim U." (a review must not publish a full name)."""
    parts = name.split()
    if not parts:
        return "A buyer"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


class EngagementService:
    """The only file other modules may import from this module."""

    def __init__(
        self,
        repo: EngagementRepository,
        catalog: CatalogService,
        orders: OrdersService,
        sellers: SellersService,
        accounts: SellerAccountsService,
        users: UsersService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.orders = orders
        self.sellers = sellers
        self.accounts = accounts
        self.users = users
        self.admin = admin

    # ------------------------------------------------------------------ wishlist
    async def wishlist(self, user_id: uuid.UUID) -> WishlistOut:
        ids = await self.repo.wishlist(user_id)
        return WishlistOut(product_ids=ids, items=await self.catalog.cards_by_ids(ids))

    async def save(self, user_id: uuid.UUID, product_id: uuid.UUID) -> WishlistOut:
        ids = await self.repo.wishlist(user_id)
        if product_id not in ids:
            if len(ids) >= WISHLIST_MAX:
                raise WishlistFull(WISHLIST_MAX)
            await self.catalog.visible_product(product_id)
            await self.repo.save(user_id, product_id)
        return await self.wishlist(user_id)

    async def unsave(self, user_id: uuid.UUID, product_id: uuid.UUID) -> WishlistOut:
        await self.repo.unsave(user_id, product_id)
        return await self.wishlist(user_id)

    # ------------------------------------------------------------------ writing reviews
    async def photo_upload_url(
        self, user_id: uuid.UUID, content_type: str, size_bytes: int
    ) -> UploadUrlOut:
        return await self.catalog.create_upload_url(user_id, content_type, size_bytes)

    async def prepare_photo(self, user_id: uuid.UUID, key: str) -> str:
        """The uploaded file is queued for resizing; returns the key to send with the review."""
        done = await self.catalog.confirm_upload(
            user_id, key, product_id=None, variant_id=None, alt=""
        )
        return done.main_key

    async def reviewable(self, user_id: uuid.UUID) -> list[ReviewableItem]:
        items = await self.orders.delivered_items(user_id)
        done = await self.repo.reviewed_items([i.order_item_id for i in items])
        return [
            ReviewableItem(
                order_item_id=i.order_item_id,
                product_id=i.product_id,
                product_name=i.product_name,
                product_slug=i.product_slug,
                variant_name=i.variant_name,
                image_url=i.image_url,
                order_number=i.order_number,
                delivered_at=i.delivered_at,
            )
            for i in items
            if i.order_item_id not in done
        ]

    async def add_review(
        self, user_id: uuid.UUID, product_id: uuid.UUID, data: ReviewIn
    ) -> ReviewOut:
        # the product lock keeps two reviews from working out the stars at the same time
        product = await self.catalog.visible_product(product_id, lock=True)
        items = await self.orders.delivered_items(user_id, product_id=product_id)
        if data.order_item_id:
            items = [i for i in items if i.order_item_id == data.order_item_id]
        if not items:
            raise NotAVerifiedBuyer
        done = await self.repo.reviewed_items([i.order_item_id for i in items])
        open_items = sorted(
            (i for i in items if i.order_item_id not in done), key=lambda i: i.delivered_at
        )
        if not open_items:
            raise AlreadyReviewed
        row = Review(
            product_id=product_id,
            seller_id=product.seller_id,
            user_id=user_id,
            order_item_id=open_items[0].order_item_id,
            rating=data.rating,
            title=data.title.strip(),
            body=data.body.strip(),
            photo_keys=list(dict.fromkeys(data.photo_keys)),
            verified_buyer=True,
            helpful_count=0,
        )
        await self.repo.add(row)
        await self._recount(row)
        await self.accounts.notify_in_app(
            product.seller_id,
            "seller_review",
            f"A buyer gave {product.name} {data.rating} of 5 stars.",
        )
        (out,) = await self._outs([row])
        return out

    async def helpful(self, user_id: uuid.UUID, review_id: uuid.UUID) -> HelpfulOut:
        row = await self._review(review_id, lock=True)
        if row.hidden_at is not None:
            raise ReviewNotFound
        if row.user_id == user_id:
            raise OwnReview
        if await self.repo.vote(review_id, user_id):
            row.helpful_count += 1
            await self.repo.flush()
        return HelpfulOut(helpful_count=row.helpful_count)

    # ------------------------------------------------------------------ reading reviews
    async def product_reviews(
        self,
        product_id: uuid.UUID,
        sort: str,
        with_photos: bool,
        cursor: str | None,
        limit: int,
    ) -> ReviewPage:
        await self.catalog.visible_product(product_id)
        after: tuple[Any, uuid.UUID] | None = None
        if cursor:
            raw, last_id = decode_keyset(cursor)
            key: Any = datetime.fromisoformat(raw) if sort == "newest" else int(raw)
            after = (key, uuid.UUID(last_id))
        rows = await self.repo.product_reviews(product_id, sort, with_photos, after, limit + 1)
        next_cursor = None
        if len(rows) > limit:
            last = rows[limit - 1]
            value: object = {
                "newest": last.created_at.isoformat(),
                "helpful": last.helpful_count,
                "rating": last.rating,
            }[sort]
            next_cursor = encode_keyset(value, str(last.id))
        stars = await self.repo.star_counts(product_id=product_id)
        return ReviewPage(
            items=await self._outs(rows[:limit]),
            next_cursor=next_cursor,
            summary=self._summary(stars),
        )

    async def mine(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[MyReviewOut]:
        rows = await self.repo.reviews(user_id=user_id, after=_after(cursor), limit=limit + 1)
        return CursorPage(items=await self._mine_outs(rows[:limit]), next_cursor=_next(rows, limit))

    # ------------------------------------------------------------------ the shop
    async def shop_reviews(
        self, context: SellerContext, unanswered: bool, cursor: str | None, limit: int
    ) -> CursorPage[MyReviewOut]:
        require_permission(context, "products")
        rows = await self.repo.reviews(
            seller_id=context.seller_id,
            unanswered=unanswered,
            after=_after(cursor),
            limit=limit + 1,
        )
        return CursorPage(items=await self._mine_outs(rows[:limit]), next_cursor=_next(rows, limit))

    async def reply(self, context: SellerContext, review_id: uuid.UUID, text: str) -> MyReviewOut:
        require_permission(context, "products")
        row = await self._review(review_id, lock=True)
        if row.seller_id != context.seller_id or row.hidden_at is not None:
            raise ReviewNotFound
        if row.seller_reply is not None:
            raise AlreadyReplied
        row.seller_reply, row.seller_replied_at = text, datetime.now(UTC)
        await self.repo.flush()
        (out,) = await self._mine_outs([row])
        return out

    # ------------------------------------------------------------------ moderation
    async def staff_reviews(
        self, hidden: bool | None, cursor: str | None, limit: int
    ) -> CursorPage[StaffReviewOut]:
        rows = await self.repo.reviews(hidden=hidden, after=_after(cursor), limit=limit + 1)
        return CursorPage(
            items=await self._staff_outs(rows[:limit]), next_cursor=_next(rows, limit)
        )

    async def set_hidden(
        self, review_id: uuid.UUID, staff: Staff, reason: str | None
    ) -> StaffReviewOut:
        """Hide a review (with a reason) or show it again (reason None)."""
        row = await self._review(review_id)
        await self.catalog.visible_product(row.product_id, lock=True)
        row = await self._review(review_id, lock=True)
        row.hidden_at = datetime.now(UTC) if reason else None
        row.hidden_by = staff.user_id if reason else None
        row.hidden_reason = reason
        await self.repo.flush()
        await self._recount(row)
        await self.admin.record_audit(
            action="review.hide" if reason else "review.show",
            entity_type="review",
            entity_id=str(row.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            after={"reason": reason},
            ip=staff.ip,
        )
        (out,) = await self._staff_outs([row])
        return out

    # ------------------------------------------------------------------ questions
    async def ask(self, user_id: uuid.UUID, product_id: uuid.UUID, body: str) -> QuestionOut:
        product = await self.catalog.visible_product(product_id)
        row = Question(
            product_id=product_id, seller_id=product.seller_id, user_id=user_id, body=body
        )
        await self.repo.add(row)
        await self.accounts.notify_in_app(
            product.seller_id,
            "seller_question",
            f"New question about {product.name}: {body[:120]} Answer it: "
            f"{get_settings().site_link('/seller/questions')}",
        )
        (out,) = await self._question_outs([row])
        return out

    async def product_questions(
        self, product_id: uuid.UUID, cursor: str | None, limit: int
    ) -> CursorPage[QuestionOut]:
        await self.catalog.visible_product(product_id)
        rows = await self.repo.questions(
            product_id=product_id, after=_after(cursor), limit=limit + 1
        )
        return CursorPage(
            items=await self._question_outs(rows[:limit]), next_cursor=_next(rows, limit)
        )

    async def shop_questions(
        self, context: SellerContext, unanswered: bool, cursor: str | None, limit: int
    ) -> CursorPage[ShopQuestionOut]:
        require_permission(context, "products")
        rows = await self.repo.questions(
            seller_id=context.seller_id,
            unanswered=unanswered,
            after=_after(cursor),
            limit=limit + 1,
        )
        return CursorPage(
            items=await self._shop_question_outs(rows[:limit]), next_cursor=_next(rows, limit)
        )

    async def answer(
        self, context: SellerContext, question_id: uuid.UUID, text: str
    ) -> ShopQuestionOut:
        require_permission(context, "products")
        row = await self.repo.question(question_id, lock=True)
        if row is None or row.seller_id != context.seller_id:
            raise QuestionNotFound
        if row.answer is not None:
            raise AlreadyAnswered
        row.answer, row.answered_at = text, datetime.now(UTC)
        await self.repo.flush()
        (out,) = await self._shop_question_outs([row])
        return out

    # ------------------------------------------------------------------ inside
    async def _review(self, review_id: uuid.UUID, *, lock: bool = False) -> Review:
        row = await self.repo.review(review_id, lock=lock)
        if row is None:
            raise ReviewNotFound
        return row

    @staticmethod
    def _summary(stars: dict[int, int]) -> ReviewSummary:
        count = sum(stars.values())
        total = sum(star * n for star, n in stars.items())
        return ReviewSummary(
            average=round(total / count, 2) if count else 0,
            count=count,
            stars={star: stars.get(star, 0) for star in range(1, 6)},
        )

    async def _recount(self, row: Review) -> None:
        product = self._summary(await self.repo.star_counts(product_id=row.product_id))
        await self.catalog.set_rating(row.product_id, product.average, product.count)
        shop = self._summary(await self.repo.star_counts(seller_id=row.seller_id))
        positive = shop.stars[4] + shop.stars[5]
        await self.sellers.set_rating(
            row.seller_id,
            shop.average,
            round(positive * 100 / shop.count) if shop.count else 0,
        )

    async def _outs(self, rows: list[Review]) -> list[ReviewOut]:
        names = await self.users.names(list({r.user_id for r in rows}))
        return [
            ReviewOut(
                id=r.id,
                product_id=r.product_id,
                rating=r.rating,
                title=r.title,
                body=r.body,
                photo_urls=[u for k in r.photo_keys if (u := public_url(k))],
                author=short_name(names.get(r.user_id, "")),
                verified_buyer=r.verified_buyer,
                helpful_count=r.helpful_count,
                seller_reply=r.seller_reply,
                seller_replied_at=r.seller_replied_at,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def _mine_outs(self, rows: list[Review]) -> list[MyReviewOut]:
        refs = await self.catalog.product_refs(list({r.product_id for r in rows}))
        return [
            MyReviewOut(
                **out.model_dump(),
                product_name=refs[row.product_id].name,
                product_slug=refs[row.product_id].slug,
                hidden=row.hidden_at is not None,
            )
            for row, out in zip(rows, await self._outs(rows), strict=True)
        ]

    async def _staff_outs(self, rows: list[Review]) -> list[StaffReviewOut]:
        shops = await self.sellers.contacts(list({r.seller_id for r in rows}))
        return [
            StaffReviewOut(
                **out.model_dump(),
                shop_name=shops[row.seller_id].shop_name if row.seller_id in shops else "",
                hidden_reason=row.hidden_reason,
            )
            for row, out in zip(rows, await self._mine_outs(rows), strict=True)
        ]

    async def _question_outs(self, rows: list[Question]) -> list[QuestionOut]:
        names = await self.users.names(list({r.user_id for r in rows}))
        return [
            QuestionOut(
                id=r.id,
                product_id=r.product_id,
                body=r.body,
                author=short_name(names.get(r.user_id, "")),
                answer=r.answer,
                answered_at=r.answered_at,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def _shop_question_outs(self, rows: list[Question]) -> list[ShopQuestionOut]:
        refs = await self.catalog.product_refs(list({r.product_id for r in rows}))
        return [
            ShopQuestionOut(
                **out.model_dump(),
                product_name=refs[row.product_id].name,
                product_slug=refs[row.product_id].slug,
            )
            for row, out in zip(rows, await self._question_outs(rows), strict=True)
        ]
