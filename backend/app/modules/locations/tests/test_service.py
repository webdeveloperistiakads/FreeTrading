"""Business rule tests for locations."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.exceptions import DistrictNotFound, DivisionNotFound, UpazilaNotFound
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService

DATA = {
    "divisions": [
        {
            "name_en": "Dhaka",
            "name_bn": "ঢাকা",
            "bbs_code": "30",
            "districts": [
                {
                    "name_en": "Dhaka",
                    "name_bn": "ঢাকা",
                    "bbs_code": "3026",
                    "upazilas": [
                        {"name_en": "Savar", "name_bn": "সাভার", "bbs_code": "302656"},
                        {"name_en": "Dhamrai", "name_bn": "ধামরাই", "bbs_code": "302618"},
                    ],
                },
                {
                    "name_en": "Gazipur",
                    "name_bn": "গাজীপুর",
                    "bbs_code": "3033",
                    "upazilas": [
                        {"name_en": "Kaliakair", "name_bn": "কালিয়াকৈর", "bbs_code": "303340"}
                    ],
                },
            ],
        }
    ]
}


def _service(session: AsyncSession) -> LocationsService:
    return LocationsService(LocationsRepository(session))


async def test_import_marks_inside_dhaka_from_the_setting(db_session: AsyncSession) -> None:
    inside = {
        "districts": ["Gazipur"],
        "upazilas": {"Dhaka": ["Savar"]},
        "extra_areas": {"Dhaka": [{"name_en": "Dhaka City", "name_bn": "ঢাকা সিটি"}]},
        "extra_areas_inside_dhaka": True,
    }
    service = _service(db_session)
    summary = await service.import_locations(DATA, inside)
    assert (summary.divisions, summary.districts, summary.upazilas) == (1, 2, 4)
    assert summary.inside_dhaka_districts == 1
    assert summary.inside_dhaka_upazilas == 3  # Savar, the extra area, Kaliakair (inside district)

    dhaka = (await service.list_districts())[0]
    by_name = {u.name_en: u for u in await service.list_upazilas(dhaka.id)}
    assert by_name["Savar"].is_inside_dhaka is True
    assert by_name["Dhamrai"].is_inside_dhaka is False
    assert await service.is_inside_dhaka(by_name["Savar"].id) is True
    assert await service.is_inside_dhaka(by_name["Dhamrai"].id) is False
    assert await service.is_inside_dhaka(uuid.uuid4()) is False


async def test_unknown_parents_are_404(db_session: AsyncSession) -> None:
    service = _service(db_session)
    with pytest.raises(DivisionNotFound):
        await service.list_districts(uuid.uuid4())
    with pytest.raises(DistrictNotFound):
        await service.list_upazilas(uuid.uuid4())


async def test_import_refreshes_the_cache(db_session: AsyncSession) -> None:
    service = _service(db_session)
    assert await service.list_divisions() == []  # cached as empty
    await service.import_locations(DATA, {})
    assert len(await service.list_divisions()) == 1


async def test_areas_are_listed_in_order_and_known_inside_dhaka(db_session: AsyncSession) -> None:
    service = _service(db_session)
    inside = {"extra_areas": {"Dhaka": [{"name_en": "Dhaka City", "name_bn": "ঢাকা"}]}}
    areas = {
        "district": "Dhaka",
        "areas": [
            {"name": "Old Dhaka", "under": "Dhaka City"},
            {"name": "Uttara", "under": "Dhaka City"},
            {"name": "Not Listed", "under": "Dhaka City"},
            {"name": "Ignored", "under": "Missing"},
        ],
    }
    summary = await service.import_locations(DATA, inside, areas)
    assert summary.areas == 3

    listed = await service.list_areas()
    assert [a.name for a in listed] == ["Old Dhaka", "Uttara", "Not Listed"]
    assert listed[0].slug == "old-dhaka"
    assert await service.is_area_inside_dhaka(listed[1].id) is True
    assert await service.is_area_inside_dhaka(uuid.uuid4()) is None
    with pytest.raises(UpazilaNotFound):
        await service.list_areas(uuid.uuid4())
