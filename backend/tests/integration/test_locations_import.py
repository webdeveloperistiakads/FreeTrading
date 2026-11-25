"""Import all of Bangladesh and read it back through the public endpoints."""

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from scripts.import_locations import run


async def test_import_loads_8_divisions_64_districts_and_all_upazilas(
    db_session: AsyncSession,
) -> None:
    summary, fees = await run(db_session)
    assert summary.divisions == 8
    assert summary.districts == 64
    assert summary.upazilas >= 495
    assert fees == {"inside_dhaka": 6000, "outside_dhaka": 12000}

    again, _ = await run(db_session)  # running twice changes nothing
    assert again == summary


async def test_locations_endpoints(db_session: AsyncSession, db_client: httpx.AsyncClient) -> None:
    await run(db_session)

    divisions = await db_client.get("/api/v1/locations/divisions")
    assert divisions.status_code == 200
    assert divisions.headers["cache-control"] == "public, max-age=86400"
    body = divisions.json()
    assert len(body["items"]) == 8
    assert body["next_cursor"] is None
    dhaka_division = next(d for d in body["items"] if d["name_en"] == "Dhaka")
    assert dhaka_division["name_bn"]

    all_districts = (await db_client.get("/api/v1/locations/districts")).json()["items"]
    assert len(all_districts) == 64
    in_division = (
        await db_client.get(f"/api/v1/locations/districts?division_id={dhaka_division['id']}")
    ).json()["items"]
    assert len(in_division) == 13
    dhaka = next(d for d in in_division if d["name_en"] == "Dhaka")

    upazilas = (
        await db_client.get(f"/api/v1/locations/upazilas?district_id={dhaka['id']}")
    ).json()["items"]
    names = {u["name_en"]: u for u in upazilas}
    assert names["Dhaka North City Corporation"]["is_inside_dhaka"] is True
    assert names["Dhaka South City Corporation"]["is_inside_dhaka"] is True
    assert names["Savar"]["is_inside_dhaka"] is False  # editable in scripts/data/inside_dhaka.json


async def test_locations_errors(db_session: AsyncSession, db_client: httpx.AsyncClient) -> None:
    await run(db_session)
    missing_param = await db_client.get("/api/v1/locations/upazilas")
    assert missing_param.status_code == 422
    assert missing_param.json()["error"]["code"] == "validation_error"

    bad_uuid = await db_client.get("/api/v1/locations/districts?division_id=abc")
    assert bad_uuid.status_code == 422

    unknown = "00000000-0000-0000-0000-000000000000"
    assert (
        await db_client.get(f"/api/v1/locations/districts?division_id={unknown}")
    ).status_code == 404
    not_found = await db_client.get(f"/api/v1/locations/upazilas?district_id={unknown}")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "district_not_found"


async def test_second_request_is_served_from_the_cache(
    db_session: AsyncSession, db_client: httpx.AsyncClient
) -> None:
    await run(db_session)
    first = await db_client.get("/api/v1/locations/divisions")
    await db_session.execute(text("DELETE FROM areas"))
    await db_session.execute(text("DELETE FROM upazilas"))
    await db_session.execute(text("DELETE FROM districts"))
    await db_session.execute(text("DELETE FROM divisions"))
    second = await db_client.get("/api/v1/locations/divisions")
    assert second.json() == first.json()


async def test_areas_endpoint(db_session: AsyncSession, db_client: httpx.AsyncClient) -> None:
    summary, _ = await run(db_session)
    assert summary.areas == 15

    divisions = (await db_client.get("/api/v1/locations/divisions")).json()["items"]
    dhaka_division = next(d for d in divisions if d["name_en"] == "Dhaka")
    districts = (
        await db_client.get(f"/api/v1/locations/districts?division_id={dhaka_division['id']}")
    ).json()["items"]
    dhaka = next(d for d in districts if d["name_en"] == "Dhaka")
    upazilas = (
        await db_client.get(f"/api/v1/locations/upazilas?district_id={dhaka['id']}")
    ).json()["items"]
    north = next(u for u in upazilas if u["name_en"] == "Dhaka North City Corporation")

    res = await db_client.get(f"/api/v1/locations/areas?upazila_id={north['id']}")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "public, max-age=86400"
    items = res.json()["items"]
    assert [a["name"] for a in items][:3] == ["Uttara", "Mirpur", "Gulshan"]
    assert all(a["is_inside_dhaka"] for a in items)
    assert items[0]["slug"] == "uttara"

    everything = (await db_client.get("/api/v1/locations/areas")).json()["items"]
    assert len(everything) == 15

    again, _ = await run(db_session)  # repeat import changes nothing
    assert again.areas == 15

    unknown = "00000000-0000-0000-0000-000000000000"
    missing = await db_client.get(f"/api/v1/locations/areas?upazila_id={unknown}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "upazila_not_found"
    assert (await db_client.get("/api/v1/locations/areas?upazila_id=abc")).status_code == 422


async def test_all_areas_come_back_in_storefront_order(
    db_session: AsyncSession, db_client: httpx.AsyncClient
) -> None:
    await run(db_session)
    names = [a["name"] for a in (await db_client.get("/api/v1/locations/areas")).json()["items"]]
    assert names == [
        "Uttara", "Mirpur", "Dhanmondi", "Gulshan", "Banani", "Mohammadpur", "Motijheel",
        "Badda", "Rampura", "Bashundhara", "Tejgaon", "Old Dhaka", "Khilgaon", "Jatrabari", "Savar",
    ]  # fmt: skip
