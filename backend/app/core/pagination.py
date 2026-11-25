"""Cursor pagination helpers.

Phase: 1
"""

import base64
import json
from datetime import datetime

from pydantic import BaseModel

from app.core.errors import AppError


class CursorPage[T](BaseModel):
    items: list[T]
    next_cursor: str | None = None


def encode_cursor(last_id: str, created_at: datetime) -> str:
    raw = json.dumps({"id": last_id, "created_at": created_at.isoformat()})
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[str, datetime]:
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return str(data["id"]), datetime.fromisoformat(data["created_at"])
    except (ValueError, KeyError, TypeError) as exc:
        raise AppError("invalid_cursor", "The cursor is not valid.", 400) from exc
