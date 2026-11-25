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
