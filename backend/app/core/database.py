"""Async SQLAlchemy engine, session, Base model with id and timestamps.

Phase: 1
"""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any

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
from app.core.replica import ReadSession, ReplicaGate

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


def _make_engine(url: str, **connect: Any) -> AsyncEngine:
    s = get_settings()
    return create_async_engine(
        url,
        poolclass=CountingPool,
        pool_size=s.DB_POOL_SIZE,
        max_overflow=s.DB_MAX_OVERFLOW,
        pool_pre_ping=True,
        hide_parameters=True,  # error messages and logs never show the values of a query
        connect_args={**connect_args(s), **connect},
    )


def make_read_engine(url: str) -> AsyncEngine:
    """An engine for the replica. It gives up connecting quickly: the main database can answer."""
    return _make_engine(url, timeout=get_settings().DB_REPLICA_TIMEOUT_SECONDS)


def read_sessions(
    replica_engine: AsyncEngine, primary_engine: AsyncEngine, gate: ReplicaGate
) -> async_sessionmaker[ReadSession]:
    return async_sessionmaker(
        replica_engine,
        class_=ReadSession,
        expire_on_commit=False,
        info={"gate": gate, "fallback": primary_engine},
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


# Reports and history lists read from a replica when DATABASE_READ_URL is set and the replica is
# close enough behind (core/replica.py, docs/db-replica.md). Everything else reads and writes the
# main database, so nobody misses what they just did.
replica: ReplicaGate | None = None
ReadSessionLocal: async_sessionmaker[ReadSession] | None = None
if get_settings().DATABASE_READ_URL:
    _settings = get_settings()
    _read_engine = make_read_engine(_settings.DATABASE_READ_URL)
    replica = ReplicaGate(
        _read_engine,
        engine,
        max_lag_seconds=_settings.DB_REPLICA_MAX_LAG_SECONDS,
        check_seconds=_settings.DB_REPLICA_CHECK_SECONDS,
        timeout_seconds=_settings.DB_REPLICA_TIMEOUT_SECONDS,
    )
    ReadSessionLocal = read_sessions(_read_engine, engine, replica)


async def get_read_db(db: DbSession) -> AsyncIterator[AsyncSession]:
    """A session for reading only: the replica when it may be used, else the request's own."""
    if ReadSessionLocal is None or (replica is not None and not await replica.usable()):
        yield db
        return
    async with ReadSessionLocal() as session:
        yield session


ReadDbSession = Annotated[AsyncSession, Depends(get_read_db, scope="function")]
