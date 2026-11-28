import json
import logging
from typing import Any

import pytest

from app.core.logging import (
    JsonFormatter,
    configure_sentry,
    request_id_var,
    scrub_text,
)
from app.core.phone import mask_phone, normalize_phone


def test_normalize_phone_accepts_three_forms() -> None:
    assert normalize_phone("01712345678") == "+8801712345678"
    assert normalize_phone("8801712345678") == "+8801712345678"
    assert normalize_phone("+8801712345678") == "+8801712345678"
    assert normalize_phone("+880 1712-345678") == "+8801712345678"


def test_normalize_phone_rejects_bad_numbers() -> None:
    assert normalize_phone("01212345678") is None  # operator 012 does not exist
    assert normalize_phone("0171234567") is None  # too short
    assert normalize_phone("017123456789") is None  # too long
    assert normalize_phone("hello") is None


def test_mask_phone() -> None:
    assert mask_phone("+8801712345678") == "+88017\u2022\u2022\u2022\u2022\u2022678"
    assert mask_phone("01712345678") == "+88017\u2022\u2022\u2022\u2022\u2022678"
    assert mask_phone("not a phone") == "not a phone"


def _format(message: str, **extra: object) -> dict[str, object]:
    record = logging.LogRecord("t", logging.INFO, "f.py", 1, message, (), None)
    for key, value in extra.items():
        setattr(record, key, value)
    token = request_id_var.set("req-1")
    try:
        out: dict[str, object] = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    return out


def test_logs_never_contain_secrets_or_full_phones() -> None:
    line = _format(
        "sent otp to 01712345678",
        password="hunter2",
        otp_code="123456",
        access_token="abc",
        phone="+8801712345678",
        nested={"refresh_token": "zzz", "note": "call 8801812345678"},
    )
    text = json.dumps(line)
    for secret in ("hunter2", "123456", "abc", "zzz", "01712345678", "8801812345678"):
        assert secret not in text
    assert line["request_id"] == "req-1"
    assert line["phone"] == "+88017\u2022\u2022\u2022\u2022\u2022678"


def test_scrub_text_masks_every_phone() -> None:
    assert "01712345678" not in scrub_text("a 01712345678 b +8801912345678")


def test_sentry_starts_only_with_a_dsn() -> None:
    assert configure_sentry("", "development") is False


def test_sentry_collects_nothing_a_person_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    import sentry_sdk

    options: dict[str, Any] = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **kwargs: options.update(kwargs))
    assert configure_sentry("https://key@sentry.invalid/1", "production") is True
    assert options["max_breadcrumbs"] == 0 and options["traces_sample_rate"] == 0.0
    collect = options["data_collection"]
    assert collect["stack_frame_variables"] is False and collect["http_bodies"] == []
    assert collect["cookies"] == {"mode": "off"} and collect["database_query_data"] is False
    event = {
        "request": {"url": "/api/v1/track", "data": {"phone": "01712345678"}, "headers": {}},
        "extra": {"celery-job": {"args": ["+8801712345678", "code 482913"]}},
        "user": {"ip_address": "203.0.113.9"},
        "exception": {"values": [{"type": "RuntimeError", "value": "no text to 01712345678"}]},
        "logentry": {"message": "failed for 01712345678", "params": ["482913"]},
    }
    cleaned = json.dumps(options["before_send"](event, None))
    assert "RuntimeError" in cleaned and "/api/v1/track" in cleaned
    for secret in ("01712345678", "1712345678", "482913", "203.0.113.9"):
        assert secret not in cleaned
