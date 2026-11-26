"""Public shop cards: no login, open shops only."""

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import create_seller

URL = "/api/v1/sellers"


async def test_only_open_shops_are_listed(
    db_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    for slug in ("card-a", "card-b", "card-c"):
        await create_seller(db_session, slug)
    await create_seller(db_session, "card-closed", status="in_review", is_active=False)
    seen: list[str] = []
    cursor = None
    while True:
        params: dict[str, str | int] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        body = (await db_client.get(URL, params=params)).json()
        seen += [s["slug"] for s in body["items"]]
        cursor = body["next_cursor"]
        if cursor is None:
            break
    assert {"card-a", "card-b", "card-c"} <= set(seen) and "card-closed" not in seen
    assert len(seen) == len(set(seen))
    one = await db_client.get(f"{URL}/card-a")
    assert one.status_code == 200 and "phone" not in one.json()
    for slug in ("card-closed", "nobody"):
        r = await db_client.get(f"{URL}/{slug}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "shop_not_found"
    assert (await db_client.get(URL, params={"limit": 500})).status_code == 422
    for bad in ("junk", "eyJ2IjogImEiLCAiaWQiOiAiYiJ9"):
        assert (await db_client.get(URL, params={"cursor": bad})).status_code == 400
