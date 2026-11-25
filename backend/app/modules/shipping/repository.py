"""All database queries for shipping.

Phase: 1
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.shipping.models import DeliveryZone


class ShippingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_zones(self) -> list[DeliveryZone]:
        result = await self.session.execute(select(DeliveryZone).order_by(DeliveryZone.key))
        return list(result.scalars())

    async def get_zone(self, key: str) -> DeliveryZone | None:
        result = await self.session.execute(select(DeliveryZone).where(DeliveryZone.key == key))
        return result.scalar_one_or_none()

    async def upsert_zone(self, key: str, name: str, fee_poisha: int) -> DeliveryZone:
        zone = await self.get_zone(key)
        if zone is None:
            zone = DeliveryZone(key=key, name=name, fee_poisha=fee_poisha)
            self.session.add(zone)
        else:
            zone.name, zone.fee_poisha = name, fee_poisha
        await self.session.flush()
        return zone
