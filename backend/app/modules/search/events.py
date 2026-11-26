"""Event handlers for search: keep the index in step with the catalog.

Phase: 3
"""

from typing import Any

from app.core import events
from app.modules.catalog.service import PRODUCT_CHANGED


async def on_product_changed(payload: dict[str, Any]) -> None:
    from app.workers.tasks.search_index import update_product_index

    if payload["product_id"]:
        update_product_index.delay(payload["product_id"])


def register_event_handlers() -> None:
    events.subscribe(PRODUCT_CHANGED, on_product_changed)
