"""A shop owner tries every door of another shop, with that shop's real ids.

Every /seller route with an id in its address must be in ATTEMPTS (a test checks that), so a new
route cannot be added without saying how it refuses a stranger.

Phase: 8
"""

import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from app.modules.engagement.dependencies import build_engagement_service
from app.modules.engagement.schemas import ReviewIn
from app.modules.returns.dependencies import build_return_requests
from app.modules.returns.schemas import ReturnIn, ReturnItemIn
from conftest import LoggedIn
from tests.factories import create_shop_member, create_user
from tests.factories.checkout import idempotency
from tests.factories.phase7 import picture, received_parcel
from tests.factories.seller import ShopWorld, make_world, one
from tests.security.test_route_auth import ROUTES

S = "/api/v1/seller"

# (method, route, body). {names} are filled with the victim shop's ids.
ATTEMPTS: list[tuple[str, str, dict[str, Any] | None]] = [
    (
        "PATCH",
        "/payout-accounts/{account_id}",
        {"type": "bkash", "account_name": "Thief", "account_number": "01812345678"},
    ),
    ("DELETE", "/payout-accounts/{account_id}", None),
    ("DELETE", "/members/{member_id}", None),
    ("GET", "/products/{product_id}", None),
    ("PATCH", "/products/{product_id}", {"name": "Taken over"}),
    ("DELETE", "/products/{product_id}", None),
    ("POST", "/products/{product_id}/submit", None),
    ("POST", "/products/{product_id}/variants", {"price_poisha": 1}),
    ("PATCH", "/products/{product_id}/variants/{variant_id}", {"price_poisha": 1}),
    ("DELETE", "/products/{product_id}/variants/{variant_id}", None),
    ("POST", "/products/{product_id}/images", {"key": "uploads/x/abcdefgh.jpg"}),
    (
        "PUT",
        "/products/{product_id}/images/order",
        {"image_ids": ["00000000-0000-4000-8000-000000000001"]},
    ),
    ("DELETE", "/products/{product_id}/images/{image_id}", None),
    ("PATCH", "/inventory/{variant_id}", {"stock": 0}),
    ("GET", "/orders/{number}", None),
    ("POST", "/orders/{number}/confirm", None),
    ("POST", "/orders/{number}/pack", None),
    ("POST", "/orders/{number}/cancel", {"reason": "not mine"}),
    ("POST", "/orders/{number}/book-courier", {"courier": "pathao"}),
    ("GET", "/orders/{number}/label", None),
    ("GET", "/orders/{number}/packing-slip", None),
    ("GET", "/payouts/{payout_id}/statement", None),
    ("POST", "/reviews/{review_id}/reply", {"text": "Not my customer"}),
    ("POST", "/questions/{question_id}/answer", {"text": "Not my question"}),
    ("GET", "/returns/{return_number}", None),
    ("POST", "/returns/{return_number}/approve", None),
    ("POST", "/returns/{return_number}/reject", {"reason": "not mine"}),
    ("POST", "/returns/{return_number}/book-pickup", {"courier": "pathao"}),
    ("POST", "/returns/{return_number}/received", {"restock": True}),
]

# Lists: what a stranger must never find in them.
LISTS = (
    "orders", "products", "inventory", "reviews", "questions", "returns", "members",
    "payout-accounts", "ledger", "payouts", "notifications", "stats", "balance", "shop", "kyc",
    "plans", "returns/summary",
)  # fmt: skip


def test_every_seller_route_with_an_id_is_attacked() -> None:
    def shape(path: str) -> str:
        parts = path.split("/")
        return "/".join("{}" if p.startswith("{") else p for p in parts)

    with_ids = {(m, shape(p)) for m, p, _ in ROUTES if p.startswith(f"{S}/") and "{" in p}
    covered = {(m, shape(S + p)) for m, p, _ in ATTEMPTS}
    assert sorted(with_ids - covered) == []
    plain = {p.removeprefix(f"{S}/") for m, p, _ in ROUTES if m == "GET" and p.startswith(f"{S}/")}
    assert sorted(p for p in plain if "{" not in p and p not in LISTS) == []


async def victim_ids(session: AsyncSession, world: ShopWorld) -> dict[str, str]:
    """Give shop one an order, a review, a question, a return, a payout account and a helper."""
    parcel, item_id = await received_parcel(session, world, qty=2)
    product_id = world.mine.product_id
    buyer = world.buyer.user_id
    engagement = build_engagement_service(session)
    review = await engagement.add_review(
        buyer, product_id, ReviewIn(rating=2, title="Secret review", body="Victim review text")
    )
    question = await engagement.ask(buyer, product_id, "Victim question text?")
    request = await build_return_requests(session).create(
        buyer,
        ReturnIn(
            seller_order_number=parcel,
            items=[ReturnItemIn(order_item_id=item_id, qty=1)],
            reason="changed_mind",
        ),
        idempotency()["Idempotency-Key"],
    )
    seller_id = world.context.seller_id
    account_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO seller_payout_accounts "
            "(id, seller_id, type, account_name, account_number, is_default) "
            "VALUES (:id, :s, 'bkash', 'Victim Owner', '01711111111', true)"
        ),
        {"id": account_id, "s": seller_id},
    )
    helper = (await create_user(session, name="Victim Helper", roles=())).id
    await create_shop_member(session, helper, seller_id=seller_id, role="staff")
    member_id = await one(session, "SELECT id FROM seller_members WHERE user_id = :u", u=helper)
    payout_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO payouts (id, seller_id, amount_poisha, method, account, run_date) "
            "VALUES (:id, :s, 100000, 'bkash', CAST(:account AS jsonb), now())"
        ),
        {
            "id": payout_id,
            "s": seller_id,
            "account": '{"account_name": "Victim Owner", "account_number": "01711111111"}',
        },
    )
    image_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO product_images (id, product_id, key, alt, sort_order) "
            "VALUES (:id, :p, 'images/victim.webp', '', 0)"
        ),
        {"id": image_id, "p": product_id},
    )
    await session.flush()
    return {
        "number": parcel,
        "product_id": str(product_id),
        "variant_id": str(world.mine.variant_id),
        "image_id": str(image_id),
        "review_id": str(review.id),
        "question_id": str(question.id),
        "return_number": request.number,
        "account_id": str(account_id),
        "member_id": str(member_id),
        "payout_id": str(payout_id),
    }


# Every column of every row a stranger could try to change.
WATCHED = (
    "products", "product_variants", "product_images", "seller_orders", "reviews", "product_questions",
    "return_requests", "seller_payout_accounts", "seller_members", "shipments",
)  # fmt: skip
ROWS = "(SELECT string_agg(t::text, ',' ORDER BY t.id) FROM {} t)"
# the table names come from the list above, never from outside
SNAPSHOT = "SELECT concat_ws('#', {})".format(", ".join(map(ROWS.format, WATCHED)))


@pytest.fixture
async def attack(
    seller_user: LoggedIn, db_session: AsyncSession
) -> tuple[LoggedIn, dict[str, str]]:
    me = seller_user.user.id  # read before the factories expire the session
    world = await make_world(db_session)
    await create_shop_member(db_session, me, slug="attacker-shop")
    return seller_user, await victim_ids(db_session, world)


async def test_another_shops_ids_are_not_found(
    attack: tuple[LoggedIn, dict[str, str]], db_session: AsyncSession
) -> None:
    attacker, ids = attack
    before = await one(db_session, SNAPSHOT)
    for method, route, body in ATTEMPTS:
        path = S + route.format(**ids)
        r = await attacker.client.request(method, path, json=body, headers=idempotency())
        assert r.status_code == 404, f"{method} {path}: {r.status_code} {r.text}"
    db_session.expire_all()
    assert await one(db_session, SNAPSHOT) == before


async def test_another_shops_data_is_in_no_list(
    attack: tuple[LoggedIn, dict[str, str]],
) -> None:
    attacker, ids = attack
    secrets = [
        ids["number"], ids["return_number"], ids["product_id"], ids["review_id"], ids["payout_id"],
        "Victim", "01711111111",
    ]  # fmt: skip
    for name in LISTS:
        r = await attacker.client.get(f"{S}/{name}")
        assert r.status_code == 200, f"{name}: {r.status_code} {r.text}"
        found = [s for s in secrets if s in r.text]
        assert not found, f"/seller/{name} shows {found}"


async def test_another_shops_uploads_cannot_be_claimed(
    attack: tuple[LoggedIn, dict[str, str]], db_session: AsyncSession
) -> None:
    attacker, ids = attack
    http: httpx.AsyncClient = attacker.client
    victim = await one(
        db_session,
        "SELECT seller_id FROM products WHERE id = :p",
        p=uuid.UUID(ids["product_id"]),
    )
    document = f"private/kyc/{victim}/{uuid.uuid4().hex}.jpg"
    await get_storage().put(document, picture(), "image/jpeg")
    await db_session.execute(
        text("UPDATE sellers SET status = 'pending_kyc' WHERE slug = 'attacker-shop'")
    )
    db_session.expire_all()
    r = await http.put(f"{S}/kyc", json={"nid_front_key": document})
    assert r.status_code == 400, r.text
    assert await get_storage().size(document) is not None  # and it was not deleted either
