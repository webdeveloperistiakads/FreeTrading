"""Divisions, districts, upazilas of Bangladesh (and the two delivery zones).

Loads scripts/data/locations.json. Which places count as Inside Dhaka is set in
scripts/data/inside_dhaka.json (edit it, then run this again). Safe to run many times.

Run with: python -m scripts.import_locations

Phase: 1
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db_models import load_all_models
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.schemas import ImportSummary
from app.modules.locations.service import LocationsService
from app.modules.shipping.repository import ShippingRepository
from app.modules.shipping.service import ShippingService

DATA_DIR = Path(__file__).parent / "data"


def load_json(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    return data


async def run(session: AsyncSession) -> tuple[ImportSummary, dict[str, int]]:
    service = LocationsService(LocationsRepository(session))
    summary = await service.import_locations(
        load_json("locations.json"),
        load_json("inside_dhaka.json"),
        load_json("dhaka_areas.json"),
    )
    fees = await ShippingService(ShippingRepository(session)).sync_default_zones()
    return summary, fees


async def _main() -> None:
    load_all_models()
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as session:
            summary, fees = await run(session)
            await session.commit()
    finally:
        await engine.dispose()
    print(
        f"Loaded {summary.divisions} divisions, {summary.districts} districts, "
        f"{summary.upazilas} upazilas ({summary.inside_dhaka_upazilas} upazilas/areas and "
        f"{summary.inside_dhaka_districts} districts inside Dhaka, {summary.areas} areas). "
        f"Delivery fees (poisha): {fees}"
    )


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
