"""All database queries for shipping.

Phase: 1, 5
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.shipping.models import OPEN_STATUSES, DeliveryZone, Shipment, ShipmentEvent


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

    # ------------------------------------------------------------------ shipments
    async def for_parcel(
        self, seller_order_id: uuid.UUID, *, lock: bool = False
    ) -> Shipment | None:
        query = select(Shipment).where(Shipment.seller_order_id == seller_order_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def get(self, shipment_id: uuid.UUID, *, lock: bool = False) -> Shipment | None:
        query = select(Shipment).where(Shipment.id == shipment_id)
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def find(
        self, courier: str, consignment_id: str | None, tracking_code: str | None
    ) -> Shipment | None:
        """The parcel a courier message names. Empty values never match."""
        wanted = []
        if consignment_id:
            wanted.append(Shipment.consignment_id == consignment_id)
        if tracking_code:
            wanted.append(Shipment.tracking_code == tracking_code)
        if not wanted:
            return None
        query = (
            select(Shipment)
            .where(Shipment.courier == courier, or_(*wanted))
            .limit(1)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(query)).scalar_one_or_none()

    async def stale(self, before: datetime, limit: int) -> list[Shipment]:
        """Open shipments with no news since `before`, the quietest first."""
        query = (
            select(Shipment)
            .where(
                Shipment.status.in_(OPEN_STATUSES),
                Shipment.courier != "manual",
                Shipment.last_update_at < before,
            )
            .order_by(Shipment.last_update_at)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    async def stuck_bookings(self, before: datetime, limit: int) -> list[Shipment]:
        """Bookings that never got an answer."""
        query = (
            select(Shipment)
            .where(Shipment.status.in_(("booking", "sending")), Shipment.last_update_at < before)
            .order_by(Shipment.last_update_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return list((await self.session.execute(query)).scalars())

    async def add(self, row: Shipment | ShipmentEvent) -> None:
        self.session.add(row)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    async def events(self, shipment_id: uuid.UUID) -> list[ShipmentEvent]:
        # no event is older than its parcel (a day of slack): older months are not looked at
        since = (
            select(Shipment.created_at - timedelta(days=1))
            .where(Shipment.id == shipment_id)
            .scalar_subquery()
        )
        result = await self.session.execute(
            select(ShipmentEvent)
            .where(ShipmentEvent.shipment_id == shipment_id, ShipmentEvent.created_at >= since)
            .order_by(ShipmentEvent.occurred_at, ShipmentEvent.id)
        )
        return list(result.scalars())
