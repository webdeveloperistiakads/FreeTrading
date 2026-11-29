"""Event handlers for catalog.

Phase: 3

product_changed: forget the cached pages (the search index is updated by search/events.py).
catalog.image_uploaded: queue the picture work (checking, 3 sizes, metadata removal).
"""

from typing import Any

from app.core import events
from app.core.cache import delete_prefix
from app.modules.catalog.service import CACHE_PREFIX, IMAGE_UPLOADED, PRODUCT_CHANGED
from app.modules.promotions.service import FLASH_SALE_CHANGED
from app.modules.sellers.service import SHOP_STATUS_CHANGED
from app.workers.publish import queue


async def on_product_changed(payload: dict[str, Any]) -> None:
    await delete_prefix(CACHE_PREFIX)


async def on_image_uploaded(payload: dict[str, Any]) -> None:
    from app.workers.tasks.images import process_uploaded_image

    await queue(
        process_uploaded_image,
        payload["key"],
        payload["base"],
        payload["product_id"],
        payload["variant_id"],
        payload["alt"],
    )


def register_event_handlers() -> None:
    events.subscribe(PRODUCT_CHANGED, on_product_changed)
    events.subscribe(FLASH_SALE_CHANGED, on_product_changed)
    events.subscribe(SHOP_STATUS_CHANGED, on_product_changed)
    events.subscribe(IMAGE_UPLOADED, on_image_uploaded)
