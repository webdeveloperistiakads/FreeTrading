from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.config import get_settings
from app.core.database import engine


def test_pool_settings_come_from_env() -> None:
    settings = get_settings()
    assert engine.pool.size() == settings.DB_POOL_SIZE == 10  # type: ignore[attr-defined]
    assert engine.pool._max_overflow == settings.DB_MAX_OVERFLOW == 20  # type: ignore[attr-defined]
    assert engine.pool._pre_ping is True  # type: ignore[attr-defined]


async def test_statement_timeout_is_10_seconds(db_engine: AsyncEngine) -> None:
    from app.core.database import _make_engine

    probe = _make_engine(str(db_engine.url.render_as_string(hide_password=False)))
    try:
        async with probe.connect() as conn:
            value = (await conn.execute(text("SHOW statement_timeout"))).scalar_one()
    finally:
        await probe.dispose()
    assert value == "10s"


async def test_session_works(db_session: AsyncSession) -> None:
    assert (await db_session.execute(text("SELECT 1"))).scalar_one() == 1
