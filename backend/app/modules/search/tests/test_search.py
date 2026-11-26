"""Tests for search: the in-memory engine, the service, the endpoints and the index sync.

Phase: 3
"""

import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.search import get_search_index
from app.integrations.search.base import SearchQuery
from app.integrations.search.fake import FakeSearchIndex, edit_distance, load_synonyms, words
from app.modules.catalog import events as catalog_events
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.search import events as search_events
from app.modules.search.dependencies import get_search_service
from app.workers.tasks import search_index as tasks
from tests.factories import create_category, create_product, create_seller

API = "/api/v1"


def doc(name: str, **over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": str(uuid.uuid4()),
        "slug": name.lower().replace(" ", "-"),
        "name": name,
        "brand": "",
        "category": "home",
        "category_name": "Home",
        "subcategory": None,
        "category_path": "Home > Kitchen",
        "category_slugs": ["home", "kitchen"],
        "tags": [],
        "price_poisha": 100_000,
        "compare_at_price_poisha": None,
        "rating": 4.0,
        "rating_count": 1,
        "sold_count": 1,
        "in_stock": True,
        "is_medicine": False,
        "needs_prescription": False,
        "seller_name": "S",
        "seller_slug": "s",
        "image": None,
        "images": [],
        "tint": "sand",
        "return_days": 7,
        "cod": True,
        "created_at": 1,
    }
    base.update(over)
    return base


# --------------------------------------------------------------------------- the in-memory engine
def test_words_and_edit_distance() -> None:
    assert words("Electric kettle 1.8 L, Steel!") == ["electric", "kettle", "1", "8", "l", "steel"]
    assert edit_distance("ketle", "kettle", 1) == 1
    assert edit_distance("abc", "xyz", 1) == 2  # stops past the limit
    assert edit_distance("a", "abcdef", 1) == 2
    assert "smartphone" in load_synonyms()["phone"]


async def test_typos_synonyms_prefixes_and_all_words_must_match() -> None:
    index = FakeSearchIndex()
    await index.upsert(
        [
            doc("Electric kettle 1.8 L", sold_count=5),
            doc("Smartphone 8 GB", category_path="Mobiles", sold_count=9),
            doc("Wireless earbuds", sold_count=7),
            doc("Rice cooker"),
        ]
    )

    async def find(q: str, **kw: object) -> list[str]:
        return [h["name"] for h in (await index.search(SearchQuery(q=q, **kw))).hits]  # type: ignore[arg-type]

    assert await find("ketle") == ["Electric kettle 1.8 L"]  # one missing letter
    assert await find("kettel") == ["Electric kettle 1.8 L"]  # two swapped letters = one typo
    assert await find("mobile") == ["Smartphone 8 GB"]  # a synonym of phone
    assert await find("phone") == ["Smartphone 8 GB"]
    assert await find("earbu") == ["Wireless earbuds"]  # start of a word (last word)
    assert await find("wireless buds") == []  # every word must match
    assert await find("rice cokker") == ["Rice cooker"]
    assert await find("zzzzzz") == []
    assert await find("") != []  # empty text lists everything
    assert await find("cat") == []  # 3 letters: no typos allowed


async def test_filters_sort_and_paging() -> None:
    index = FakeSearchIndex()
    await index.upsert(
        [
            doc(
                "A pan",
                price_poisha=50_000,
                rating=3.0,
                sold_count=1,
                created_at=1,
                category_slugs=["home", "kitchen"],
            ),
            doc(
                "B pan",
                price_poisha=150_000,
                rating=4.8,
                sold_count=9,
                created_at=3,
                brand="Prestige",
                in_stock=False,
            ),
            doc(
                "C pan",
                price_poisha=250_000,
                rating=4.2,
                sold_count=5,
                created_at=2,
                is_medicine=True,
                category_slugs=["medicine"],
            ),
        ]
    )

    async def find(**kw: object) -> list[str]:
        return [h["name"] for h in (await index.search(SearchQuery(q="pan", **kw))).hits]  # type: ignore[arg-type]

    assert await find(sort="price_asc") == ["A pan", "B pan", "C pan"]
    assert await find(sort="price_desc") == ["C pan", "B pan", "A pan"]
    assert await find(sort="popular") == ["B pan", "C pan", "A pan"]
    assert await find(sort="newest") == ["B pan", "C pan", "A pan"]
    assert await find(sort="rating") == ["B pan", "C pan", "A pan"]
    assert await find(sort="nonsense", rating=4.5) == ["B pan"]
    assert await find(category="kitchen", sort="price_asc") == ["A pan", "B pan"]
    assert await find(brand="prestige") == ["B pan"]
    assert await find(min_price_poisha=100_000, max_price_poisha=200_000) == ["B pan"]
    assert await find(in_stock=True, sort="price_asc") == ["A pan", "C pan"]
    assert await find(is_medicine=True) == ["C pan"]
    assert (
        await find(seller="s", sort="price_asc") == ["A pan", "B pan", "C pan"]
        and await find(seller="other") == []
    )
    assert await find(return_days=3) == []
    page = await index.search(SearchQuery(q="pan", sort="price_asc", page=2, limit=2))
    assert [h["name"] for h in page.hits] == ["C pan"] and page.total == 3
    await index.delete(["x"])
    assert await index.count() == 3
    await index.clear()
    assert await index.count() == 0


# --------------------------------------------------------------------------- service and endpoints on real data
@pytest.fixture
async def shop(db_session: AsyncSession):  # type: ignore[no-untyped-def]
    catalog_events.register_event_handlers()
    seller = await create_seller(db_session, "shop-a")
    kitchen = await create_category(db_session, "home-kitchen", name="Home & Kitchen")
    mobiles = await create_category(db_session, "mobiles", name="Mobiles")
    kettle = await create_product(
        db_session,
        seller_id=seller,
        category_id=kitchen,
        name="Electric Kettle 1.8 L",
        price_poisha=115_000,
        sold_count=9,
    )
    phone = await create_product(
        db_session,
        seller_id=seller,
        category_id=mobiles,
        name="Smartphone 8 GB",
        price_poisha=2_500_000,
    )
    hidden = await create_product(
        db_session, seller_id=seller, category_id=kitchen, name="Secret kettle", status="draft"
    )
    return {"kettle": kettle, "phone": phone, "hidden": hidden}


async def test_search_endpoint_finds_a_typo_and_never_shows_hidden_products(
    db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]
) -> None:
    response = await db_client.get(f"{API}/search?q=ketle")
    assert response.status_code == 200
    body = response.json()
    assert [i["name"] for i in body["items"]] == [
        "Electric Kettle 1.8 L"
    ]  # the draft "Secret kettle" is not there
    assert (
        body["total"] == 1 and body["pages"] == 1 and body["page"] == 1 and body["query"] == "ketle"
    )
    assert (
        body["items"][0]["price_display"] == "Tk 1,150"
        and body["items"][0]["seller_slug"] == "shop-a"
    )
    synonym = (await db_client.get(f"{API}/search?q=mobile")).json()
    assert [i["name"] for i in synonym["items"]] == ["Smartphone 8 GB"]
    cheap = (await db_client.get(f"{API}/search?q=&max_price=200000&sort=price_asc")).json()
    assert [i["name"] for i in cheap["items"]] == ["Electric Kettle 1.8 L"]
    in_cat = (await db_client.get(f"{API}/search?q=&category=mobiles")).json()
    assert [i["name"] for i in in_cat["items"]] == ["Smartphone 8 GB"]


@pytest.mark.parametrize(
    "query",
    ["page=0", "limit=0", "limit=101", "sort=best", "min_price=-5", "rating=7", "q=" + "x" * 101],
)
async def test_search_bad_input(db_client: httpx.AsyncClient, query: str) -> None:
    response = await db_client.get(f"{API}/search?{query}")
    assert response.status_code == 422 and response.json()["error"]["code"] == "validation_error"


async def test_suggestions(db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]) -> None:
    body = (await db_client.get(f"{API}/search/suggest?q=smart")).json()
    assert [p["name"] for p in body["products"]] == ["Smartphone 8 GB"]
    assert body["products"][0]["price_display"] == "Tk 25,000"
    cats = (await db_client.get(f"{API}/search/suggest?q=mobi")).json()
    assert [c["slug"] for c in cats["categories"]] == ["mobiles"]
    empty = (await db_client.get(f"{API}/search/suggest?q=")).json()
    assert empty == {"products": [], "categories": [], "brands": []}


async def test_suggestions_are_capped_at_eight(
    db_session: AsyncSession, db_client: httpx.AsyncClient
) -> None:
    seller = await create_seller(db_session, "shop-b")
    cat = await create_category(db_session, "pan-things", name="Pan things")
    for i in range(12):
        await create_product(db_session, seller_id=seller, category_id=cat, name=f"Pan number {i}")
    body = (await db_client.get(f"{API}/search/suggest?q=pan")).json()
    assert len(body["products"]) + len(body["categories"]) + len(body["brands"]) <= 8


async def test_search_is_limited_to_30_per_10_seconds(
    db_client: httpx.AsyncClient, clock: object
) -> None:
    for _ in range(30):
        assert (await db_client.get(f"{API}/search?q=a")).status_code == 200
    blocked = await db_client.get(f"{API}/search?q=a")
    assert blocked.status_code == 429 and "retry-after" in blocked.headers
    clock.advance(11)  # type: ignore[attr-defined]
    assert (await db_client.get(f"{API}/search/suggest?q=a")).status_code == 200


# --------------------------------------------------------------------------- keeping the index in step
@asynccontextmanager
async def worker_session(session: AsyncSession):  # type: ignore[no-untyped-def]
    yield session


async def test_product_changes_queue_index_updates_and_the_task_applies_them(
    db_session: AsyncSession,
    task_calls: dict[str, list[tuple[object, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    shop: dict[str, uuid.UUID],
) -> None:
    search_events.register_event_handlers()
    monkeypatch.setattr(tasks, "task_session", lambda: worker_session(db_session))
    service = build_catalog_service(db_session)
    task_calls["search_index"].clear()

    await service.set_status(shop["hidden"], "pending_review")
    await service.set_status(shop["hidden"], "active")  # goes public
    assert task_calls["search_index"][-1] == (str(shop["hidden"]),)
    assert await tasks.run_update(str(shop["hidden"])) == "indexed"
    search = get_search_service(db_session)
    assert [h.name for h in (await search.search(SearchQuery(q="secret"))).items] == [
        "Secret kettle"
    ]

    await service.set_status(shop["hidden"], "archived")  # goes private again
    assert await tasks.run_update(str(shop["hidden"])) == "removed"
    assert (await search.search(SearchQuery(q="secret"))).items == []

    await service.adjust_stock(
        (await service.get_product("smartphone-8-gb")).variants[0].id, -10, "manual"
    )
    assert task_calls["search_index"][-1] == (str(shop["phone"]),)  # stock changes reindex too


async def test_full_reindex_rebuilds_everything(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch, shop: dict[str, uuid.UUID]
) -> None:
    monkeypatch.setattr(tasks, "task_session", lambda: worker_session(db_session))
    index = get_search_index()
    await index.upsert([doc("Stale leftover")])
    await index.delete([])  # no-op
    assert await tasks.run_reindex() == 2  # the two public products
    search = get_search_service(db_session)
    await index.delete([str(shop["phone"])])
    assert await index.count() == 2  # leftover + kettle
    assert await search.reindex_all() == 2


async def test_an_empty_index_is_filled_on_the_first_search(
    db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    index = get_search_index()
    assert await index.count() == 0
    result = await get_search_service(db_session).search(SearchQuery(q="kettle"))
    assert result.total == 1 and await index.count() == 2
    assert await get_search_service(db_session).index_product(shop["hidden"]) == "removed"
    assert await get_search_service(db_session).index_product(shop["kettle"]) == "indexed"
