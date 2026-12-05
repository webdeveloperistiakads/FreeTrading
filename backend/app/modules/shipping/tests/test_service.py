"""Business rule tests for shipping."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.shipping.exceptions import UnknownDeliveryZone
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import INSIDE_DHAKA, OUTSIDE_DHAKA, ShippingService


async def test_default_zones_use_fees_from_settings(db_session: AsyncSession) -> None:
    service = ShippingService(ShippingRepository(db_session))
    await service.sync_default_zones()
    assert await service.fee_poisha(INSIDE_DHAKA) == 6000
    assert await service.fee_poisha(OUTSIDE_DHAKA) == 12000
    await service.sync_default_zones()  # again: still two zones
    assert len(await service.repo.list_zones()) == 2


async def test_unknown_zone_is_404(db_session: AsyncSession) -> None:
    service = ShippingService(ShippingRepository(db_session))
    with pytest.raises(UnknownDeliveryZone):
        await service.fee_poisha("mars")


async def test_zone_key_for() -> None:
    service = ShippingService(None)  # type: ignore[arg-type]
    assert await service.zone_key_for(True) == INSIDE_DHAKA
    assert await service.zone_key_for(False) == OUTSIDE_DHAKA


async def test_one_fee_per_order_with_a_fallback(db_session: AsyncSession) -> None:
    import uuid

    service = ShippingService(ShippingRepository(db_session))
    shops = [uuid.uuid4(), uuid.uuid4()]
    # before the zones are saved the fees come from settings
    assert await service.order_delivery_fee(INSIDE_DHAKA, shops) == 6000
    await service.sync_default_zones()
    assert await service.order_delivery_fee(OUTSIDE_DHAKA, shops) == 12000
    assert await service.order_delivery_fee(OUTSIDE_DHAKA, []) == 0
    with pytest.raises(UnknownDeliveryZone):
        await service.order_delivery_fee("mars", shops)
    zone = await service.repo.get_zone(INSIDE_DHAKA)
    assert zone is not None
    zone.is_active = False  # switched off on purpose: no fallback
    with pytest.raises(UnknownDeliveryZone):
        await service.order_delivery_fee(INSIDE_DHAKA, shops)
