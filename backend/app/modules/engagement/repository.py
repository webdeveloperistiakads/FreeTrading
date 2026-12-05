"""All database queries for engagement.

Phase: 7
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.engagement.models import Question, Review, ReviewVote, WishlistItem

_SHOWN = (Review.hidden_at.is_(None), Review.deleted_at.is_(None))


class EngagementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, row: Review | Question) -> None:
        self.session.add(row)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    # ------------------------------------------------------------------ wishlist
    async def wishlist(self, user_id: uuid.UUID) -> list[uuid.UUID]:
        query = (
            select(WishlistItem.product_id)
            .where(WishlistItem.user_id == user_id)
            .order_by(WishlistItem.created_at.desc(), WishlistItem.id)
        )
        return list((await self.session.execute(query)).scalars())

    async def save(self, user_id: uuid.UUID, product_id: uuid.UUID) -> None:
        await self.session.execute(
            insert(WishlistItem)
            .values(id=uuid.uuid4(), user_id=user_id, product_id=product_id)
            .on_conflict_do_nothing(index_elements=["user_id", "product_id"])
        )

    async def unsave(self, user_id: uuid.UUID, product_id: uuid.UUID) -> None:
        await self.session.execute(
            delete(WishlistItem).where(
                WishlistItem.user_id == user_id, WishlistItem.product_id == product_id
            )
        )

    # ------------------------------------------------------------------ reviews
    async def reviewed_items(self, item_ids: list[uuid.UUID]) -> set[uuid.UUID]:
        if not item_ids:
            return set()
        query = select(Review.order_item_id).where(Review.order_item_id.in_(item_ids))
        return set((await self.session.execute(query)).scalars())

    async def review(self, review_id: uuid.UUID, *, lock: bool = False) -> Review | None:
        query = select(Review).where(Review.id == review_id, Review.deleted_at.is_(None))
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def product_reviews(
        self,
        product_id: uuid.UUID,
        sort: str,
        with_photos: bool,
        after: tuple[Any, uuid.UUID] | None,
        limit: int,
    ) -> list[Review]:
        column: Any = {
            "newest": Review.created_at,
            "helpful": Review.helpful_count,
            "rating": Review.rating,
        }[sort]
        query = select(Review).where(Review.product_id == product_id, *_SHOWN)
        if with_photos:
            query = query.where(func.jsonb_array_length(Review.photo_keys) > 0)
        if after:
            query = query.where(tuple_(column, Review.id) < tuple_(*after))
        query = query.order_by(column.desc(), Review.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def reviews(
        self,
        *,
        user_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        unanswered: bool = False,
        hidden: bool | None = None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Review]:
        query = select(Review).where(Review.deleted_at.is_(None))
        if user_id:
            query = query.where(Review.user_id == user_id)
        if seller_id:
            query = query.where(Review.seller_id == seller_id, Review.hidden_at.is_(None))
        if unanswered:
            query = query.where(Review.seller_reply.is_(None))
        if hidden is not None:
            query = query.where(
                Review.hidden_at.is_not(None) if hidden else Review.hidden_at.is_(None)
            )
        if after:
            query = query.where(tuple_(Review.created_at, Review.id) < tuple_(*after))
        query = query.order_by(Review.created_at.desc(), Review.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def star_counts(
        self, *, product_id: uuid.UUID | None = None, seller_id: uuid.UUID | None = None
    ) -> dict[int, int]:
        query = select(Review.rating, func.count()).where(*_SHOWN).group_by(Review.rating)
        if product_id:
            query = query.where(Review.product_id == product_id)
        if seller_id:
            query = query.where(Review.seller_id == seller_id)
        return {int(r): int(n) for r, n in (await self.session.execute(query)).all()}

    async def vote(self, review_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """True when this is a new vote."""
        result = await self.session.execute(
            insert(ReviewVote)
            .values(id=uuid.uuid4(), review_id=review_id, user_id=user_id)
            .on_conflict_do_nothing(index_elements=["review_id", "user_id"])
            .returning(ReviewVote.id)
        )
        return result.scalar_one_or_none() is not None

    # ------------------------------------------------------------------ questions
    async def question(self, question_id: uuid.UUID, *, lock: bool = False) -> Question | None:
        query = select(Question).where(Question.id == question_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def questions(
        self,
        *,
        product_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
        unanswered: bool = False,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Question]:
        query = select(Question)
        if product_id:
            query = query.where(Question.product_id == product_id)
        if seller_id:
            query = query.where(Question.seller_id == seller_id)
        if unanswered:
            query = query.where(Question.answer.is_(None))
        if after:
            query = query.where(tuple_(Question.created_at, Question.id) < tuple_(*after))
        query = query.order_by(Question.created_at.desc(), Question.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())
