"""Update Meilisearch when products change, and the nightly full reindex.

Phase: 3
"""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_limits import long_job, outside_wait
from app.event_handlers import register_all
from app.integrations.search import get_search_index
from app.modules.catalog.dependencies import build_catalog_service
from app.modules.search.service import SearchService
from app.workers.celery_app import celery_app
from app.workers.db import task_session


def _service(session: AsyncSession) -> SearchService:
    return SearchService(get_search_index(), build_catalog_service(session))


async def run_update(product_id: str) -> str:
    register_all()
    async with task_session() as session:
        await outside_wait(session)
        return await _service(session).index_product(uuid.UUID(product_id))


async def run_reindex() -> int:
    register_all()
    async with task_session() as session:
        await long_job(session, "search.reindex")
        await outside_wait(session)  # each batch is sent to the search engine
        return await _service(session).reindex_all()


@celery_app.task(
    name="search_index.update_product_index",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def update_product_index(product_id: str) -> str:
    """Add, update or remove one product in the search index."""
    return asyncio.run(run_update(product_id))


@celery_app.task(name="search_index.reindex_all")
def reindex_all() -> int:
    """Rebuild the whole search index (every night)."""
    return asyncio.run(run_reindex())
