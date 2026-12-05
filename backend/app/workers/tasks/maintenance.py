"""Housekeeping jobs: delete expired idempotency keys and old login sessions.

Phase: 1
"""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.core.db_limits import long_job
from app.core.idempotency import delete_expired_keys
from app.core.partition_archive import archive
from app.core.partitions import create_ahead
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


async def _cleanup_staff() -> int:
    from app.modules.admin.staff_dependencies import build_staff_auth_service, build_team_service

    async with task_session() as session:
        await long_job(session, "maintenance.cleanup")
        released = await build_team_service(session).release_old_contacts()
        return released + await build_staff_auth_service(session).clean_up()


@celery_app.task(name="maintenance.cleanup_staff")
def cleanup_staff() -> int:
    """Sign in attempts older than 180 days, long ended staff sessions, and the email and phone
    of accounts deleted more than 90 days ago. Runs every day (see schedules.py)."""
    return asyncio.run(_cleanup_staff())


async def _partitions() -> dict[str, Any]:
    async with task_session() as session:
        made, failed = await create_ahead(session)
    settings = get_settings()
    archived: list[dict[str, Any]] = []
    # removing old months needs the owner of the tables; off unless somebody switched it on
    if settings.PARTITION_AUTO_ARCHIVE and settings.DATABASE_MIGRATE_URL:
        archived = await archive(settings.DATABASE_MIGRATE_URL)
    failed += [item["partition"] for item in archived if "failed" in item]
    if failed:  # the task shows as failed; what could be done is done
        raise RuntimeError(f"partitions not looked after: {', '.join(failed)}")
    return {"created": made, "archived": [i["partition"] for i in archived if "rows" in i]}


@celery_app.task(name="maintenance.partitions")
def partitions() -> dict[str, Any]:
    """Make the next months of the partitioned tables (and archive old ones where switched on).
    Runs every day (see schedules.py)."""
    return asyncio.run(_partitions())
