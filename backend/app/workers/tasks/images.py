"""Check uploaded pictures, make the three sizes, strip metadata, attach to the product.

Phase: 3
"""

import asyncio
import logging
import uuid

from app.core.db_limits import outside_wait
from app.event_handlers import register_all
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.catalog.exceptions import InvalidImage
from app.workers.celery_app import celery_app
from app.workers.db import task_session

logger = logging.getLogger("freya.images")


async def run_process(
    key: str, base: str, product_id: str | None, variant_id: str | None, alt: str
) -> bool:
    register_all()
    async with task_session() as session:
        await outside_wait(session)  # the picture is read, resized and stored
        service = build_catalog_service(session)
        try:
            return await service.process_uploaded_image(
                key,
                base,
                uuid.UUID(product_id) if product_id else None,
                uuid.UUID(variant_id) if variant_id else None,
                alt,
            )
        except InvalidImage:
            logger.warning("rejected an uploaded picture", extra={"key": key})
            return False


@celery_app.task(name="images.process_uploaded_image")
def process_uploaded_image(
    key: str, base: str, product_id: str | None, variant_id: str | None, alt: str
) -> bool:
    return asyncio.run(run_process(key, base, product_id, variant_id, alt))
