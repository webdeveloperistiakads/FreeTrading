"""All database queries for sellers.

Phase: 3
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sellers.models import Seller


class SellersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_many(self, ids: list[uuid.UUID]) -> list[Seller]:
        if not ids:
            return []
        return list(
            (await self.session.execute(select(Seller).where(Seller.id.in_(ids)))).scalars()
        )

    async def get_by_slug(self, slug: str) -> Seller | None:
        return (
            await self.session.execute(select(Seller).where(Seller.slug == slug))
        ).scalar_one_or_none()

    async def inactive_ids(self) -> list[uuid.UUID]:
        result = await self.session.execute(select(Seller.id).where(Seller.is_active.is_(False)))
        return list(result.scalars())

    async def upsert(self, slug: str, values: dict[str, object]) -> Seller:
        row = await self.get_by_slug(slug)
        if row is None:
            row = Seller(slug=slug, name=str(values["name"]))
            self.session.add(row)
        for key, value in values.items():
            setattr(row, key, value)
        await self.session.flush()
        return row
