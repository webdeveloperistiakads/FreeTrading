"""Async SQLAlchemy engine, session, Base model with id and timestamps.

Phase: 1
"""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core import events
from app.core.config import get_settings
from app.core.db_limits import connect_args
from app.core.metrics import CountingPool

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class IdTimestampMixin:
    """Adds id (UUID), created_at and updated_at (timezone aware, UTC) to a table."""

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


def _make_engine(url: str) -> AsyncEngine:
    s = get_settings()
    return create_async_engine(
        url,
        poolclass=CountingPool,
        pool_size=s.DB_POOL_SIZE,
        max_overflow=s.DB_MAX_OVERFLOW,
        pool_pre_ping=True,
        hide_parameters=True,  # error messages and logs never show the values of a query
        connect_args=connect_args(s),
    )


engine = _make_engine(get_settings().DATABASE_URL)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """One session per request.

    Commits when the request succeeds and rolls back on error. Events published during
    the request (core/events.py) run only after the commit, and are dropped on rollback.
    """
    async with SessionLocal() as session:
        collector = events.start_collecting()
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            await events.compensate()
            events.discard(collector)
            raise
        else:
            await events.flush(collector)


DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]


# Reports read from a replica when DATABASE_READ_URL is set.
_read_url = get_settings().DATABASE_READ_URL
ReadSessionLocal = (
    async_sessionmaker(_make_engine(_read_url), expire_on_commit=False) if _read_url else None
)


async def get_read_db(db: DbSession) -> AsyncIterator[AsyncSession]:
    """A session for reading only: the replica when there is one, else the request's own."""
    if ReadSessionLocal is None:
        yield db
        return
    async with ReadSessionLocal() as session:
        yield session


ReadDbSession = Annotated[AsyncSession, Depends(get_read_db, scope="function")]
