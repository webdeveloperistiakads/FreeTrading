"""Stops double orders from double clicks.

Phase: 1
"""

import hashlib
import json
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import Header
from sqlalchemy import DateTime, Integer, String, UniqueConstraint, delete, func, select, update
from sqlalchemy.dialects.postgresql import JSONB, UUID, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.errors import AppError

IDEMPOTENCY_TTL = timedelta(hours=24)

IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        min_length=8,
        max_length=128,
        description="Unique value per attempt. Repeating it returns the first response.",
    ),
]


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_idempotency_keys_user_key"),)


def hash_request(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


async def with_idempotency_key(
    session: AsyncSession,
    *,
    key: str,
    user_id: uuid.UUID,
    request_payload: Any,
    action: Callable[[], Awaitable[tuple[int, dict[str, Any]]]],
) -> tuple[int, dict[str, Any]]:
    """Run action once per (user, key). A repeat returns the first response.

    action returns (status_code, json_body). It runs in the caller's transaction, so if it
    fails nothing is stored and the client may retry with the same key. The same key with a
    different payload is refused (409), and so is a repeat while the first call is still running.
    """
    request_hash = hash_request(request_payload)
    inserted = await session.execute(
        insert(IdempotencyRecord)
        .values(key=key, user_id=user_id, request_hash=request_hash)
        .on_conflict_do_nothing(constraint="uq_idempotency_keys_user_key")
        .returning(IdempotencyRecord.id)
    )
    record_id = inserted.scalar_one_or_none()
    if record_id is not None:
        status_code, body = await action()
        await session.execute(
            update(IdempotencyRecord)
            .where(IdempotencyRecord.id == record_id)
            .values(response_status=status_code, response_body=body)
        )
        return status_code, body

    existing = (
        await session.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.user_id == user_id, IdempotencyRecord.key == key
            )
        )
    ).scalar_one()
    if existing.request_hash != request_hash:
        raise AppError(
            "idempotency_key_reused",
            "This Idempotency-Key was already used with different data.",
            409,
        )
    if existing.response_status is None or existing.response_body is None:
        raise AppError(
            "idempotency_in_progress", "The first request is still being processed.", 409
        )
    return existing.response_status, existing.response_body


async def delete_expired_keys(session: AsyncSession, now: datetime | None = None) -> int:
    """Delete keys older than 24 hours. Returns how many were deleted."""
    cutoff = (now or datetime.now(UTC)) - IDEMPOTENCY_TTL
    result = await session.execute(
        delete(IdempotencyRecord).where(IdempotencyRecord.created_at < cutoff)
    )
    return int(result.rowcount or 0)  # type: ignore[attr-defined]
