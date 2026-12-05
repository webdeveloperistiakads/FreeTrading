import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import httpx
from fastapi import Body
from fastapi.responses import JSONResponse
from sqlalchemy import BigInteger, func, select
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from app.api.deps import DbSession
from app.core.database import Base
from app.core.idempotency import (
    IdempotencyKey,
    IdempotencyRecord,
    delete_expired_keys,
    with_idempotency_key,
)
from app.main import create_app

USER = uuid.UUID("00000000-0000-0000-0000-000000000001")


class IdemProbe(Base):
    """Test only: one row per real execution of the guarded action."""

    __tablename__ = "idem_probe"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    amount: Mapped[int] = mapped_column(BigInteger)


def _app() -> Any:
    app = create_app()

    @app.post("/_pay")
    async def pay(
        session: DbSession,
        key: IdempotencyKey,
        body: Annotated[dict[str, int], Body()],
    ) -> Any:
        async def action() -> tuple[int, dict[str, Any]]:
            row = IdemProbe(amount=body["amount"])
            session.add(row)
            await session.flush()
            return 201, {"id": str(row.id), "amount": row.amount}

        status, payload = await with_idempotency_key(
            session, key=key, user_id=USER, request_payload=body, action=action
        )
        return JSONResponse(payload, status_code=status)

    return app


async def test_same_key_returns_same_response_and_creates_one_row(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    transport = httpx.ASGITransport(app=_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        headers = {"Idempotency-Key": "order-attempt-0001"}
        first = await http.post("/_pay", json={"amount": 125000}, headers=headers)
        second = await http.post("/_pay", json={"amount": 125000}, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    async with app_db() as session:
        assert await session.scalar(select(func.count()).select_from(IdemProbe)) == 1
        assert await session.scalar(select(func.count()).select_from(IdempotencyRecord)) == 1


async def test_same_key_with_different_data_is_refused(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    transport = httpx.ASGITransport(app=_app(), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        headers = {"Idempotency-Key": "order-attempt-0002"}
        await http.post("/_pay", json={"amount": 100}, headers=headers)
        other = await http.post("/_pay", json={"amount": 999}, headers=headers)
        assert other.status_code == 409
        assert other.json()["error"]["code"] == "idempotency_key_reused"
        missing = await http.post("/_pay", json={"amount": 100})
        assert missing.status_code == 422


async def test_failed_action_stores_nothing_so_retry_works(
    app_db: async_sessionmaker[AsyncSession],
) -> None:
    app = create_app()
    attempts: list[int] = []

    @app.post("/_flaky")
    async def flaky(session: DbSession, key: IdempotencyKey) -> dict[str, int]:
        async def action() -> tuple[int, dict[str, Any]]:
            attempts.append(1)
            if len(attempts) == 1:
                raise RuntimeError("first try fails")
            return 200, {"attempt": len(attempts)}

        _, payload = await with_idempotency_key(
            session, key=key, user_id=USER, request_payload={}, action=action
        )
        return payload

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        headers = {"Idempotency-Key": "flaky-key-0001"}
        assert (await http.post("/_flaky", headers=headers)).status_code == 500
        retry = await http.post("/_flaky", headers=headers)
    assert retry.status_code == 200
    assert retry.json() == {"attempt": 2}


async def test_cleanup_deletes_only_keys_older_than_24_hours(db_session: AsyncSession) -> None:
    now = datetime.now(UTC)
    for key, age in (("old-key-00001", timedelta(hours=25)), ("new-key-00001", timedelta(hours=1))):
        db_session.add(
            IdempotencyRecord(key=key, user_id=USER, request_hash="x", created_at=now - age)
        )
    await db_session.flush()
    assert await delete_expired_keys(db_session, now=now) == 1
    remaining = (await db_session.execute(select(IdempotencyRecord.key))).scalars().all()
    assert remaining == ["new-key-00001"]
