"""A database session for Celery tasks (they run outside a web request, so no get_db).

Phase: 3
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db_limits import server_settings
from app.db_models import load_all_models


@asynccontextmanager
async def task_session() -> AsyncIterator[AsyncSession]:
    """Commits when the block ends normally, rolls back on an error."""
    load_all_models()
    engine = create_async_engine(
        get_settings().DATABASE_URL,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"server_settings": server_settings()},
    )
    try:
        # one connection for the whole task: a job that commits many times (the payout run) must
        # not log in to the database again after each commit
        async with (
            engine.connect() as connection,
            AsyncSession(connection, expire_on_commit=False) as session,
        ):
            try:
                yield session
                await session.commit()
            except BaseException:
                await session.rollback()
                raise
    finally:
        await engine.dispose()
