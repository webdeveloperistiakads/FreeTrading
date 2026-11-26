"""Business rules for locations; the only place other modules may call.

Phase: 1
"""

import re
import uuid
from typing import Any

from app.core.cache import cached, delete_prefix
from app.modules.locations.exceptions import DistrictNotFound, DivisionNotFound, UpazilaNotFound
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.schemas import (
    AreaOut,
    DistrictOut,
    DivisionOut,
    ImportSummary,
    UpazilaOut,
)

CACHE_TTL_SECONDS = 24 * 60 * 60
CACHE_PREFIX = "locations:"


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


class LocationsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: LocationsRepository) -> None:
        self.repo = repo

    @cached(CACHE_TTL_SECONDS, lambda self: f"{CACHE_PREFIX}divisions")
    async def list_divisions(self) -> list[DivisionOut]:
        rows = await self.repo.list_divisions()
        return [DivisionOut.model_validate(row) for row in rows]

    async def list_districts(self, division_id: uuid.UUID | None = None) -> list[DistrictOut]:
        items = await self._districts(division_id)
        if (
            not items
            and division_id is not None
            and not await self.repo.division_exists(division_id)
        ):
            raise DivisionNotFound(division_id)
        return items

    async def list_upazilas(self, district_id: uuid.UUID) -> list[UpazilaOut]:
        items = await self._upazilas(district_id)
        if not items and not await self.repo.district_exists(district_id):
            raise DistrictNotFound(district_id)
        return items

    async def place_names(
        self, division_id: uuid.UUID, district_id: uuid.UUID, upazila_id: uuid.UUID | None
    ) -> tuple[str, str, str | None]:
        """English names (division, district, upazila) for an order's address snapshot."""
        district = await self.repo.get_district(district_id)
        if district is None:
            raise DistrictNotFound(district_id)
        division = next((d for d in await self.list_divisions() if d.id == division_id), None)
        upazila = await self.repo.get_upazila(upazila_id) if upazila_id else None
        return (
            division.name_en if division else "",
            district.name_en,
            upazila.name_en if upazila else None,
        )

    async def list_areas(self, upazila_id: uuid.UUID | None = None) -> list[AreaOut]:
        """Active neighbourhoods: all of them, or those under one upazila / city corporation."""
        items = await self._areas(upazila_id)
        if not items and upazila_id is not None and not await self.repo.upazila_exists(upazila_id):
            raise UpazilaNotFound(upazila_id)
        return items

    async def is_area_inside_dhaka(self, area_id: uuid.UUID) -> bool | None:
        """True or False for a known area, None when the area does not exist."""
        area = await self.repo.get_area(area_id)
        return None if area is None else area.is_inside_dhaka

    async def location_chain_is_valid(
        self, division_id: uuid.UUID, district_id: uuid.UUID, upazila_id: uuid.UUID | None
    ) -> bool:
        """The district belongs to the division and the upazila (if given) to the district."""
        district = await self.repo.get_district(district_id)
        if district is None or district.division_id != division_id:
            return False
        if upazila_id is None:
            return True
        upazila = await self.repo.get_upazila(upazila_id)
        return upazila is not None and upazila.district_id == district_id

    async def is_delivery_inside_dhaka(
        self, district_id: uuid.UUID, upazila_id: uuid.UUID | None, area: str
    ) -> bool:
        """Inside Dhaka when the district or upazila is flagged, or the area is a Dhaka one."""
        district = await self.repo.get_district(district_id)
        if district is not None and district.is_inside_dhaka:
            return True
        if upazila_id is not None:
            upazila = await self.repo.get_upazila(upazila_id)
            if upazila is not None and upazila.is_inside_dhaka:
                return True
        return await self.repo.area_inside_dhaka(area, upazila_id)

    async def is_inside_dhaka(self, upazila_id: uuid.UUID) -> bool:
        """True when the upazila (or area), or its whole district, counts as Inside Dhaka."""
        found = await self.repo.get_upazila_with_district(upazila_id)
        if found is None:
            return False
        upazila, district = found
        return upazila.is_inside_dhaka or district.is_inside_dhaka

    @cached(
        CACHE_TTL_SECONDS,
        lambda self, division_id=None: f"{CACHE_PREFIX}districts:{division_id or 'all'}",
    )
    async def _districts(self, division_id: uuid.UUID | None = None) -> list[DistrictOut]:
        rows = await self.repo.list_districts(division_id)
        return [DistrictOut.model_validate(row) for row in rows]

    @cached(CACHE_TTL_SECONDS, lambda self, district_id: f"{CACHE_PREFIX}upazilas:{district_id}")
    async def _upazilas(self, district_id: uuid.UUID) -> list[UpazilaOut]:
        rows = await self.repo.list_upazilas(district_id)
        return [UpazilaOut.model_validate(row) for row in rows]

    @cached(
        CACHE_TTL_SECONDS,
        lambda self, upazila_id=None: f"{CACHE_PREFIX}areas:{upazila_id or 'all'}",
    )
    async def _areas(self, upazila_id: uuid.UUID | None = None) -> list[AreaOut]:
        rows = await self.repo.list_areas(upazila_id)
        return [AreaOut.model_validate(row) for row in rows]

    async def import_areas(self, areas_data: dict[str, Any]) -> int:
        """Load neighbourhoods under their city corporation (scripts/data/dhaka_areas.json)."""
        district = areas_data["district"]
        inside = bool(areas_data.get("is_inside_dhaka", True))
        count = 0
        for order, area in enumerate(areas_data["areas"]):
            upazila = await self.repo.find_upazila(district, area["under"])
            if upazila is None:
                continue
            await self.repo.upsert_area(
                upazila.id, area["name"], slugify(area["name"]), inside, order
            )
            count += 1
        return count

    async def import_locations(
        self,
        data: dict[str, Any],
        inside_dhaka: dict[str, Any],
        areas_data: dict[str, Any] | None = None,
    ) -> ImportSummary:
        """Load (or update) every division, district and upazila. Safe to run again.

        data is scripts/data/locations.json; inside_dhaka is scripts/data/inside_dhaka.json.
        """
        inside_districts = set(inside_dhaka.get("districts", []))
        inside_upazilas: dict[str, list[str]] = inside_dhaka.get("upazilas", {})
        extra_areas: dict[str, list[dict[str, str]]] = inside_dhaka.get("extra_areas", {})
        extra_inside = bool(inside_dhaka.get("extra_areas_inside_dhaka", True))

        for div in data["divisions"]:
            division = await self.repo.upsert_division(
                div["name_en"], div["name_bn"], div.get("bbs_code")
            )
            for dist in div["districts"]:
                name = dist["name_en"]
                district = await self.repo.upsert_district(
                    division.id,
                    name,
                    dist["name_bn"],
                    dist.get("bbs_code"),
                    name in inside_districts,
                )
                inside_names = set(inside_upazilas.get(name, []))
                for upa in dist["upazilas"]:
                    await self.repo.upsert_upazila(
                        district.id,
                        upa["name_en"],
                        upa["name_bn"],
                        upa.get("bbs_code"),
                        name in inside_districts or upa["name_en"] in inside_names,
                    )
                for area in extra_areas.get(name, []):
                    await self.repo.upsert_upazila(
                        district.id, area["name_en"], area["name_bn"], None, extra_inside
                    )
        if areas_data is not None:
            await self.import_areas(areas_data)
        await delete_prefix(CACHE_PREFIX)
        divisions, districts, upazilas, inside_d, inside_u = await self.repo.counts()
        return ImportSummary(
            divisions=divisions,
            districts=districts,
            upazilas=upazilas,
            inside_dhaka_districts=inside_d,
            inside_dhaka_upazilas=inside_u,
            areas=await self.repo.count_areas(),
        )
