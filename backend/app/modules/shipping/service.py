"""Business rules for shipping; the only place other modules may call.

Phase: 1
"""

from app.core.config import get_settings
from app.modules.shipping.exceptions import UnknownDeliveryZone
from app.modules.shipping.repository import ShippingRepository

INSIDE_DHAKA = "inside_dhaka"
OUTSIDE_DHAKA = "outside_dhaka"


class ShippingService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: ShippingRepository) -> None:
        self.repo = repo

    async def sync_default_zones(self) -> dict[str, int]:
        """Create or update the two delivery zones with the fees from settings."""
        settings = get_settings()
        wanted = {
            INSIDE_DHAKA: ("Inside Dhaka", settings.INSIDE_DHAKA_FEE_POISHA),
            OUTSIDE_DHAKA: ("Outside Dhaka", settings.OUTSIDE_DHAKA_FEE_POISHA),
        }
        for key, (name, fee) in wanted.items():
            await self.repo.upsert_zone(key, name, fee)
        return {key: fee for key, (_, fee) in wanted.items()}

    async def fee_poisha(self, zone_key: str) -> int:
        zone = await self.repo.get_zone(zone_key)
        if zone is None or not zone.is_active:
            raise UnknownDeliveryZone(zone_key)
        return zone.fee_poisha

    async def zone_key_for(self, inside_dhaka: bool) -> str:
        return INSIDE_DHAKA if inside_dhaka else OUTSIDE_DHAKA
