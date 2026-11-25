"""Housekeeping jobs: delete expired idempotency keys.

Phase: 1
"""

import asyncio
from datetime import UTC, datetime, timedelta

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


async def _cleanup_sessions() -> int:
    from app.modules.auth.repository import AuthRepository

    engine = create_async_engine(get_settings().DATABASE_URL, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as session:
            # Only the sessions repository is needed here, so no users service.
            repo = AuthRepository(session)
            now = datetime.now(UTC)
            deleted = await repo.delete_stale(now - timedelta(days=30), now - timedelta(days=7))
            await session.commit()
            return deleted
    finally:
        await engine.dispose()


@celery_app.task(name="maintenance.cleanup_sessions")
def cleanup_sessions() -> int:
    """Delete login sessions that ended long ago. Runs every day (see schedules.py)."""
    return asyncio.run(_cleanup_sessions())
