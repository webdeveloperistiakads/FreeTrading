"""Housekeeping jobs: delete expired idempotency keys.

Phase: 1
"""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.idempotency import delete_expired_keys
from app.workers.celery_app import celery_app


async def _cleanup_idempotency_keys() -> int:
    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as session:
            deleted = await delete_expired_keys(session)
            await session.commit()
            return deleted
    finally:
        await engine.dispose()


@celery_app.task(name="maintenance.cleanup_idempotency_keys")
def cleanup_idempotency_keys() -> int:
    """Delete idempotency keys older than 24 hours. Runs every hour (see schedules.py)."""
    return asyncio.run(_cleanup_idempotency_keys())
