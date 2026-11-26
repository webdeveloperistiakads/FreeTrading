"""Event handlers for content: forget the cached home page when products change.

Phase: 3
"""

from typing import Any

from app.core import events
from app.core.cache import delete_prefix
from app.modules.catalog.service import PRODUCT_CHANGED
from app.modules.content.service import CACHE_PREFIX, CONTENT_CHANGED
from app.modules.promotions.service import FLASH_SALE_CHANGED


async def on_product_changed(payload: dict[str, Any]) -> None:
    await delete_prefix(CACHE_PREFIX)


def register_event_handlers() -> None:
    events.subscribe(PRODUCT_CHANGED, on_product_changed)
    events.subscribe(FLASH_SALE_CHANGED, on_product_changed)
    events.subscribe(CONTENT_CHANGED, on_product_changed)
