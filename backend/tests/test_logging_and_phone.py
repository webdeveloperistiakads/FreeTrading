import json
import logging

from app.core.logging import JsonFormatter, configure_sentry, request_id_var, scrub_text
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
