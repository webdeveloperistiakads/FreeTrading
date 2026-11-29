"""Housekeeping jobs: delete expired idempotency keys and old login sessions.

Phase: 1
"""

import asyncio

from app.core.db_limits import long_job
from app.core.idempotency import delete_expired_keys
from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def _cleanup_idempotency_keys() -> int:
    async with task_session() as session:
        await long_job(session, "maintenance.cleanup")
        return await delete_expired_keys(session)


@celery_app.task(name="maintenance.cleanup_idempotency_keys")
def cleanup_idempotency_keys() -> int:
    """Delete idempotency keys older than 24 hours. Runs every hour (see schedules.py)."""
    return asyncio.run(_cleanup_idempotency_keys())


async def _cleanup_sessions() -> int:
    from app.modules.auth.dependencies import build_auth_service

    async with task_session() as session:
        await long_job(session, "maintenance.cleanup")
        return await build_auth_service(session).delete_stale_sessions()


@celery_app.task(name="maintenance.cleanup_sessions")
def cleanup_sessions() -> int:
    """Delete login sessions that ended long ago. Runs every day (see schedules.py)."""
    return asyncio.run(_cleanup_sessions())
