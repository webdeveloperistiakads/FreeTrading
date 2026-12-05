"""Event handlers for promotions.

Phase: 6

After an admin changes a flash sale, its fast stock counters are dropped; the next buyer builds
them again from the database.
"""

import logging
from typing import Any

from redis.exceptions import RedisError

from app.core import events
from app.core.redis import get_redis
from app.modules.promotions.service import FLASH_SALE_CHANGED

logger = logging.getLogger("freya.promotions")


async def drop_counters(payload: dict[str, Any]) -> None:
    keys = payload.get("counter_keys") or []
    if not keys:
        return
    try:
        await get_redis().delete(*keys)
    except RedisError as exc:
        logger.warning("flash counter unavailable", extra={"error": str(exc)})


def register_event_handlers() -> None:
    events.subscribe(FLASH_SALE_CHANGED, drop_counters)
