"""API tests for engagement.

Phase: 7
"""

import uuid
from collections.abc import Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.integrations.storage import get_storage
from conftest import LoggedIn
from tests.factories import DEFAULT_PASSWORD, create_user
from tests.factories.phase7 import phone_of, picture, received_parcel
from tests.factories.seller import make_world

V = "/api/v1"
ID = str(uuid.uuid4())
MINE = [
    ("GET", "/wishlist"),
    ("POST", "/wishlist"),
    ("DELETE", f"/wishlist/{ID}"),
    ("POST", f"/products/{ID}/reviews"),
    ("GET", "/reviews/reviewable"),
    ("GET", "/reviews/mine"),
    ("POST", "/reviews/upload-url"),
    ("POST", "/reviews/photos"),
    ("POST", f"/reviews/{ID}/helpful"),
    ("POST", f"/products/{ID}/questions"),
]
SHOP = [
    ("GET", "/seller/reviews"),
    ("POST", f"/seller/reviews/{ID}/reply"),
    ("GET", "/seller/questions"),
    ("POST", f"/seller/questions/{ID}/answer"),
]


@pytest.mark.parametrize(("method", "path"), MINE + SHOP)
async def test_guests(db_client: httpx.AsyncClient, method: str, path: str) -> None:
    assert (await db_client.request(method, V + path, json={})).status_code == 401


async def test_customers_are_not_shops(customer_user: LoggedIn) -> None:
    for method, path in SHOP:
        r = await customer_user.client.request(method, V + path, json={"text": "Hello"})
        assert r.status_code == 403, f"{method} {path}"


async def test_bad_input(customer_user: LoggedIn) -> None:
    http = customer_user.client
    for path, body in (
        ("/wishlist", {"product_id": "x"}),
        (f"/products/{ID}/reviews", {"rating": 6}),
        (f"/products/{ID}/reviews", {"rating": 0}),
        (f"/products/{ID}/reviews", {"rating": 5, "photo_keys": ["private/x.jpg"]}),
        (f"/products/{ID}/questions", {"body": "?"}),
        ("/reviews/upload-url", {"content_type": "text/html", "size_bytes": 5}),
        ("/reviews/photos", {}),
    ):
        assert (await http.post(V + path, json=body)).status_code == 422, path
    assert (await http.delete(f"{V}/wishlist/nope")).status_code == 422
    assert (await http.get(f"{V}/products/{ID}/reviews?sort=worst")).status_code == 422
    assert (await http.get(f"{V}/products/nope/questions")).status_code == 422
    assert (await http.get(f"{V}/products/{ID}/reviews")).status_code == 404
    assert (await http.post(f"{V}/wishlist", json={"product_id": ID})).status_code == 404


async def sign_in(new_client: Callable[[], httpx.AsyncClient], phone: str) -> httpx.AsyncClient:
    http = new_client()
    r = await http.post(f"{V}/auth/login", json={"identifier": phone, "password": DEFAULT_PASSWORD})
    assert r.status_code == 200, r.text
    return http


async def test_wishlist_reviews_and_questions_over_http(
    new_client: Callable[[], httpx.AsyncClient],
    db_session: AsyncSession,
    task_calls: dict[str, list[tuple[object, ...]]],
) -> None:
    owner = await create_user(db_session, roles=(Role.SELLER_OWNER,))
    owner_phone = str(owner.phone)
    world = await make_world(db_session, owner_id=owner.id)
    await received_parcel(db_session, world)
    me = await sign_in(new_client, await phone_of(db_session, world.buyer.user_id))
    shop = await sign_in(new_client, owner_phone)
    voter = await sign_in(new_client, str((await create_user(db_session)).phone))
    guest = new_client()
    product = str(world.mine.product_id)

    saved = await me.post(f"{V}/wishlist", json={"product_id": product})
    assert saved.json()["product_ids"] == [product]
    assert (await me.get(f"{V}/wishlist")).json()["items"][0]["id"] == product
    assert (await me.delete(f"{V}/wishlist/{product}")).json()["product_ids"] == []

    link = await me.post(
        f"{V}/reviews/upload-url",
        json={"content_type": "image/jpeg", "size_bytes": len(picture())},
    )
    assert link.status_code == 200, link.text
    await get_storage().put(link.json()["key"], picture(), "image/jpeg")
    photo = await me.post(f"{V}/reviews/photos", json={"key": link.json()["key"]})
    assert photo.status_code == 202, photo.text
    assert task_calls["images"]
    assert (await me.get(f"{V}/reviews/reviewable")).json()
    made = await me.post(
        f"{V}/products/{product}/reviews",
        json={"rating": 4, "title": "Good", "photo_keys": [photo.json()["photo_key"]]},
    )
    assert made.status_code == 201, made.text
    twice = await me.post(f"{V}/products/{product}/reviews", json={"rating": 4})
    assert twice.status_code == 409
    not_bought = await voter.post(f"{V}/products/{product}/reviews", json={"rating": 4})
    assert not_bought.status_code == 403
    listed = await guest.get(f"{V}/products/{product}/reviews?with_photos=true&sort=helpful")
    assert listed.json()["summary"] == {
        "average": 4.0,
        "count": 1,
        "stars": {"1": 0, "2": 0, "3": 0, "4": 1, "5": 0},
    }
    review = made.json()["id"]
    assert (await voter.post(f"{V}/reviews/{review}/helpful")).json() == {"helpful_count": 1}
    assert (await me.get(f"{V}/reviews/mine")).json()["items"][0]["id"] == review
    assert (await shop.get(f"{V}/seller/reviews")).json()["items"]
    reply = await shop.post(f"{V}/seller/reviews/{review}/reply", json={"text": "Thanks"})
    assert reply.status_code == 200, reply.text

    asked = await me.post(f"{V}/products/{product}/questions", json={"body": "Is it new?"})
    assert asked.status_code == 201
    assert (await guest.get(f"{V}/products/{product}/questions")).json()["items"]
    assert (await shop.get(f"{V}/seller/questions?unanswered=true")).json()["items"]
    answered = await shop.post(
        f"{V}/seller/questions/{asked.json()['id']}/answer", json={"text": "Yes"}
    )
    assert answered.json()["answer"] == "Yes"
