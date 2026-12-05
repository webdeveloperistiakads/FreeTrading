"""All database queries for locations.

Phase: 1
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Area, District, Division, Upazila


class LocationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_divisions(self) -> list[Division]:
        result = await self.session.execute(select(Division).order_by(Division.name_en))
        return list(result.scalars())

    async def list_districts(self, division_id: uuid.UUID | None) -> list[District]:
        query = select(District).order_by(District.name_en)
        if division_id is not None:
            query = query.where(District.division_id == division_id)
        return list((await self.session.execute(query)).scalars())

    async def list_upazilas(self, district_id: uuid.UUID) -> list[Upazila]:
        query = select(Upazila).where(Upazila.district_id == district_id).order_by(Upazila.name_en)
        return list((await self.session.execute(query)).scalars())

    async def list_areas(self, upazila_id: uuid.UUID | None) -> list[Area]:
        query = select(Area).where(Area.is_active.is_(True)).order_by(Area.sort_order, Area.name)
        if upazila_id is not None:
            query = query.where(Area.upazila_id == upazila_id)
        return list((await self.session.execute(query)).scalars())

    async def get_district(self, district_id: uuid.UUID) -> District | None:
        return (
            await self.session.execute(select(District).where(District.id == district_id))
        ).scalar_one_or_none()

    async def get_upazila(self, upazila_id: uuid.UUID) -> Upazila | None:
        return (
            await self.session.execute(select(Upazila).where(Upazila.id == upazila_id))
        ).scalar_one_or_none()

    async def area_inside_dhaka(self, name: str, upazila_id: uuid.UUID | None) -> bool:
        """True when an active Inside Dhaka area has this name (under this upazila if given)."""
        query = select(Area.id).where(
            func.lower(Area.name) == name.lower(),
            Area.is_active.is_(True),
            Area.is_inside_dhaka.is_(True),
        )
        if upazila_id is not None:
            query = query.where(Area.upazila_id == upazila_id)
        return (await self.session.execute(query.limit(1))).first() is not None

    async def get_area(self, area_id: uuid.UUID) -> Area | None:
        return (
            await self.session.execute(select(Area).where(Area.id == area_id))
        ).scalar_one_or_none()

    async def upazila_exists(self, upazila_id: uuid.UUID) -> bool:
        return (
            await self.session.execute(select(Upazila.id).where(Upazila.id == upazila_id))
        ).first() is not None

    async def find_upazila(self, district_name: str, upazila_name: str) -> Upazila | None:
        return (
            await self.session.execute(
                select(Upazila)
                .join(District, District.id == Upazila.district_id)
                .where(District.name_en == district_name, Upazila.name_en == upazila_name)
            )
        ).scalar_one_or_none()

    async def upsert_area(
        self, upazila_id: uuid.UUID, name: str, slug: str, inside: bool, sort_order: int
    ) -> Area:
        row = (
            await self.session.execute(
                select(Area).where(Area.upazila_id == upazila_id, Area.slug == slug)
            )
        ).scalar_one_or_none()
        if row is None:
            row = Area(upazila_id=upazila_id, slug=slug)
            self.session.add(row)
        row.name, row.is_inside_dhaka, row.sort_order = name, inside, sort_order
        await self.session.flush()
        return row

    async def division_exists(self, division_id: uuid.UUID) -> bool:
        return (
            await self.session.execute(select(Division.id).where(Division.id == division_id))
        ).first() is not None

    async def district_exists(self, district_id: uuid.UUID) -> bool:
        return (
            await self.session.execute(select(District.id).where(District.id == district_id))
        ).first() is not None

    async def get_upazila_with_district(
        self, upazila_id: uuid.UUID
    ) -> tuple[Upazila, District] | None:
        row = (
            await self.session.execute(
                select(Upazila, District)
                .join(District, District.id == Upazila.district_id)
                .where(Upazila.id == upazila_id)
            )
        ).first()
        return None if row is None else (row[0], row[1])

    async def upsert_division(self, name_en: str, name_bn: str, bbs_code: str | None) -> Division:
        row = (
            await self.session.execute(select(Division).where(Division.name_en == name_en))
        ).scalar_one_or_none()
        if row is None:
            row = Division(name_en=name_en, name_bn=name_bn, bbs_code=bbs_code)
            self.session.add(row)
        else:
            row.name_bn, row.bbs_code = name_bn, bbs_code
        await self.session.flush()
        return row

    async def upsert_district(
        self, division_id: uuid.UUID, name_en: str, name_bn: str, bbs_code: str | None, inside: bool
    ) -> District:
        row = (
            await self.session.execute(
                select(District).where(
                    District.division_id == division_id, District.name_en == name_en
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = District(division_id=division_id, name_en=name_en)
            self.session.add(row)
        row.name_bn, row.bbs_code, row.is_inside_dhaka = name_bn, bbs_code, inside
        await self.session.flush()
        return row

    async def upsert_upazila(
        self, district_id: uuid.UUID, name_en: str, name_bn: str, bbs_code: str | None, inside: bool
    ) -> Upazila:
        row = (
            await self.session.execute(
                select(Upazila).where(
                    Upazila.district_id == district_id, Upazila.name_en == name_en
                )
            )
        ).scalar_one_or_none()
        if row is None:
            row = Upazila(district_id=district_id, name_en=name_en)
            self.session.add(row)
        row.name_bn, row.bbs_code, row.is_inside_dhaka = name_bn, bbs_code, inside
        await self.session.flush()
        return row

    async def count_areas(self) -> int:
        return int(
            (await self.session.execute(select(func.count()).select_from(Area))).scalar_one()
        )

    async def counts(self) -> tuple[int, int, int, int, int]:
        async def count(query: object) -> int:
            return int((await self.session.execute(query)).scalar_one())  # type: ignore[call-overload]

        return (
            await count(select(func.count()).select_from(Division)),
            await count(select(func.count()).select_from(District)),
            await count(select(func.count()).select_from(Upazila)),
            await count(select(func.count()).select_from(District).where(District.is_inside_dhaka)),
            await count(select(func.count()).select_from(Upazila).where(Upazila.is_inside_dhaka)),
        )
