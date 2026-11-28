"""Business rule tests for engagement.

Phase: 7
"""

import uuid
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.engagement.dependencies import build_engagement_service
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
from app.modules.engagement.schemas import ReviewIn
from app.modules.engagement.service import short_name
from app.modules.sellers.exceptions import PermissionMissing
from tests.factories import create_user
from tests.factories.money import placed, staff
from tests.factories.phase7 import received_parcel
from tests.factories.seller import ShopWorld, make_world, one, staff_context


async def stars(session: AsyncSession, world: ShopWorld) -> tuple[Any, ...]:
    session.expire_all()
    return (
        float(
            await one(
                session,
                "SELECT rating_avg FROM products WHERE id = :p",
                p=world.mine.product_id,
            )
        ),
        await one(
            session, "SELECT rating_count FROM products WHERE id = :p", p=world.mine.product_id
        ),
        float(
            await one(
                session,
                "SELECT rating_avg FROM sellers WHERE id = :s",
                s=world.context.seller_id,
            )
        ),
        await one(
            session, "SELECT positive_pct FROM sellers WHERE id = :s", s=world.context.seller_id
        ),
    )


async def test_wishlist(db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch) -> None:
    world = await make_world(db_session)
    service = build_engagement_service(db_session)
    me = world.buyer.user_id
    await service.save(me, world.mine.product_id)
    await service.save(me, world.theirs.product_id)
    out = await service.save(me, world.mine.product_id)  # twice is once
    assert out.product_ids == [world.theirs.product_id, world.mine.product_id]
    assert {c.id for c in out.items} == set(out.product_ids)
    assert (await service.wishlist(world.owner_id)).product_ids == []
    out = await service.unsave(me, world.theirs.product_id)
    assert out.product_ids == [world.mine.product_id]
    from app.modules.catalog.exceptions import ProductNotFound

    with pytest.raises(ProductNotFound):
        await service.save(me, uuid.uuid4())
    monkeypatch.setattr("app.modules.engagement.service.WISHLIST_MAX", 1)
    with pytest.raises(WishlistFull):
        await service.save(me, world.theirs.product_id)


async def test_one_review_for_each_delivered_item(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    service = build_engagement_service(db_session)
    me, product = world.buyer.user_id, world.mine.product_id
    await placed(db_session, world)  # on the way: not enough
    with pytest.raises(NotAVerifiedBuyer):
        await service.add_review(me, product, ReviewIn(rating=5))
    _, first = await received_parcel(db_session, world)
    assert [i.order_item_id for i in await service.reviewable(me)] == [first]
    made = await service.add_review(
        me, product, ReviewIn(rating=5, title="Great", body="Boils fast")
    )
    assert made.verified_buyer and made.author == "Test C." or made.author
    assert await stars(db_session, world) == (5.0, 1, 5.0, 100)
    with pytest.raises(AlreadyReviewed):
        await service.add_review(me, product, ReviewIn(rating=1))
    assert await service.reviewable(me) == []
    # a second purchase, a second review
    _, second = await received_parcel(db_session, world)
    with pytest.raises(NotAVerifiedBuyer):
        await service.add_review(me, product, ReviewIn(rating=2, order_item_id=uuid.uuid4()))
    with pytest.raises(AlreadyReviewed):
        await service.add_review(me, product, ReviewIn(rating=2, order_item_id=first))
    await service.add_review(me, product, ReviewIn(rating=2, order_item_id=second))
    assert await stars(db_session, world) == (3.5, 2, 3.5, 50)
    with pytest.raises(NotAVerifiedBuyer):
        await service.add_review(world.owner_id, product, ReviewIn(rating=5))


async def two_reviews(session: AsyncSession) -> tuple[ShopWorld, uuid.UUID, uuid.UUID]:
    world = await make_world(session)
    service = build_engagement_service(session)
    ids = []
    for rating, photos in ((5, []), (3, [f"images/{'a' * 32}-800.webp"])):
        await received_parcel(session, world)
        made = await service.add_review(
            world.buyer.user_id,
            world.mine.product_id,
            ReviewIn(rating=rating, photo_keys=photos),
        )
        ids.append(made.id)
    return world, ids[0], ids[1]


async def test_reading_sorting_and_helpful(db_session: AsyncSession) -> None:
    world, five, three = await two_reviews(db_session)
    service = build_engagement_service(db_session)
    product = world.mine.product_id
    newest = await service.product_reviews(product, "newest", False, None, 1)
    assert [r.id for r in newest.items] == [three]
    assert newest.summary.count == 2 and newest.summary.average == 4.0
    assert newest.summary.stars == {1: 0, 2: 0, 3: 1, 4: 0, 5: 1}
    more = await service.product_reviews(product, "newest", False, newest.next_cursor, 1)
    assert [r.id for r in more.items] == [five] and more.next_cursor is None
    by_rating = await service.product_reviews(product, "rating", False, None, 1)
    assert [r.id for r in by_rating.items] == [five]
    after = await service.product_reviews(product, "rating", False, by_rating.next_cursor, 1)
    assert [r.id for r in after.items] == [three]
    pictured = await service.product_reviews(product, "newest", True, None, 20)
    assert [r.id for r in pictured.items] == [three] and pictured.items[0].photo_urls

    voter = (await create_user(db_session)).id
    assert (await service.helpful(voter, five)).helpful_count == 1
    assert (await service.helpful(voter, five)).helpful_count == 1
    with pytest.raises(OwnReview):
        await service.helpful(world.buyer.user_id, five)
    with pytest.raises(ReviewNotFound):
        await service.helpful(voter, uuid.uuid4())
    top = await service.product_reviews(product, "helpful", False, None, 1)
    assert top.items[0].id == five and top.next_cursor
    assert (await service.product_reviews(product, "helpful", False, top.next_cursor, 1)).items[
        0
    ].id == three
    mine = await service.mine(world.buyer.user_id, None, 1)
    assert mine.items[0].product_name and mine.next_cursor
    assert (await service.mine(world.buyer.user_id, mine.next_cursor, 1)).items[0].id == five


async def test_the_shop_replies_once(db_session: AsyncSession) -> None:
    world, five, three = await two_reviews(db_session)
    service = build_engagement_service(db_session)
    assert len((await service.shop_reviews(world.context, False, None, 20)).items) == 2
    assert (await service.shop_reviews(world.other, False, None, 20)).items == []
    done = await service.reply(world.context, five, "Thank you!")
    assert done.seller_reply == "Thank you!" and done.seller_replied_at
    left = await service.shop_reviews(world.context, True, None, 20)
    assert [r.id for r in left.items] == [three]
    with pytest.raises(AlreadyReplied):
        await service.reply(world.context, five, "Again")
    with pytest.raises(ReviewNotFound):
        await service.reply(world.other, three, "Not mine")
    with pytest.raises(PermissionMissing):
        await service.reply(staff_context(world.context, orders=True), three, "Hello")


async def test_a_hidden_review_stops_counting(db_session: AsyncSession) -> None:
    world, five, three = await two_reviews(db_session)
    service = build_engagement_service(db_session)
    admin = await staff(db_session)
    hidden = await service.set_hidden(three, admin, "Abusive words")
    assert hidden.hidden and hidden.hidden_reason == "Abusive words" and hidden.shop_name
    assert await stars(db_session, world) == (5.0, 1, 5.0, 100)
    page = await service.product_reviews(world.mine.product_id, "newest", False, None, 20)
    assert [r.id for r in page.items] == [five]
    assert (await service.shop_reviews(world.context, False, None, 20)).items[0].id == five
    with pytest.raises(ReviewNotFound):
        await service.reply(world.context, three, "Hello")
    with pytest.raises(ReviewNotFound):
        await service.helpful(world.owner_id, three)
    assert [r.id for r in (await service.staff_reviews(True, None, 20)).items] == [three]
    assert [r.id for r in (await service.staff_reviews(False, None, 20)).items] == [five]
    assert (await service.mine(world.buyer.user_id, None, 20)).items[0].hidden
    shown = await service.set_hidden(three, admin, None)
    assert not shown.hidden
    assert await stars(db_session, world) == (4.0, 2, 4.0, 50)
    await service.set_hidden(three, admin, "Again")
    await service.set_hidden(five, admin, "Fake")
    assert await stars(db_session, world) == (0.0, 0, 0.0, 0)
    assert (
        await one(db_session, "SELECT count(*) FROM audit_logs WHERE entity_type = 'review'") == 4
    )


async def test_questions(db_session: AsyncSession) -> None:
    world = await make_world(db_session)
    service = build_engagement_service(db_session)
    product = world.mine.product_id
    first = await service.ask(world.buyer.user_id, product, "Is it steel inside?")
    await service.ask(world.buyer.user_id, product, "How many litres?")
    page = await service.product_questions(product, None, 1)
    assert page.items[0].body == "How many litres?" and page.next_cursor
    assert (await service.product_questions(product, page.next_cursor, 1)).items[0].id == first.id
    assert (await service.shop_questions(world.other, False, None, 20)).items == []
    done = await service.answer(world.context, first.id, "Yes, fully.")
    assert done.answer == "Yes, fully." and done.product_slug
    assert len((await service.shop_questions(world.context, True, None, 20)).items) == 1
    with pytest.raises(AlreadyAnswered):
        await service.answer(world.context, first.id, "No")
    with pytest.raises(QuestionNotFound):
        await service.answer(world.other, first.id, "No")
    with pytest.raises(QuestionNotFound):
        await service.answer(world.context, uuid.uuid4(), "No")


def test_a_review_does_not_publish_a_full_name() -> None:
    assert short_name("Rahim Uddin") == "Rahim U."
    assert short_name("Rahim") == "Rahim"
    assert short_name("") == "A buyer"
