from datetime import UTC, datetime

import pytest

from app.core.errors import AppError
from app.core.pagination import decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    stamp = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert decode_cursor(encode_cursor("abc", stamp)) == ("abc", stamp)


def test_bad_cursor() -> None:
    with pytest.raises(AppError):
        decode_cursor("not-a-cursor")
