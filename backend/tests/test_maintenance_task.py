import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.idempotency import IdempotencyRecord
from app.workers.tasks.maintenance import cleanup_idempotency_keys


async def test_cleanup_task_deletes_old_keys(
    db_engine: AsyncEngine,
    app_db: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.workers.tasks.maintenance.get_settings",
        lambda: SimpleNamespace(DATABASE_URL=db_engine.url.render_as_string(hide_password=False)),
    )
    now = datetime.now(UTC)
    async with app_db() as session:
        for key, age in (("old-key-00009", 30), ("new-key-00009", 2)):
            session.add(
                IdempotencyRecord(
                    key=key,
                    user_id=uuid.uuid4(),
                    request_hash="x",
                    created_at=now - timedelta(hours=age),
                )
            )
        await session.commit()

    deleted = await asyncio.to_thread(lambda: cleanup_idempotency_keys.apply().get())
    assert deleted == 1
    async with app_db() as session:
        left = (await session.execute(select(IdempotencyRecord.key))).scalars().all()
    assert left == ["new-key-00009"]
