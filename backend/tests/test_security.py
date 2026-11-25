"""Unit tests for password hashing, one time code hashing and tokens."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    TokenExpired,
    create_access_token,
    create_signup_token,
    decode_token,
    generate_otp,
    hash_otp,
    hash_password,
    hash_token,
    new_opaque_token,
    otp_matches,
    verify_password,
)


def test_password_hash_is_argon2_and_verifies() -> None:
    hashed = hash_password("correct-horse-1")
    assert hashed.startswith("$argon2id$")
    assert hash_password("correct-horse-1") != hashed  # salted
    assert verify_password("correct-horse-1", hashed) is True
    assert verify_password("wrong", hashed) is False
    assert verify_password("anything", "not-a-hash") is False


def test_otp_hash_is_bound_to_phone_and_purpose() -> None:
    base = hash_otp("123456", phone="+8801712345678", purpose="login")
    assert len(base) == 64 and "123456" not in base
    assert otp_matches("123456", base, phone="+8801712345678", purpose="login")
    assert not otp_matches("123457", base, phone="+8801712345678", purpose="login")
    assert not otp_matches("123456", base, phone="+8801812345678", purpose="login")
    assert not otp_matches("123456", base, phone="+8801712345678", purpose="signup")


def test_generated_codes_are_six_digits(monkeypatch: pytest.MonkeyPatch) -> None:
    codes = {generate_otp() for _ in range(50)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    assert len(codes) > 40
    monkeypatch.setenv("DEV_FIXED_OTP", "123456")
    get_settings.cache_clear()
    try:
        assert generate_otp() == "123456"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_refresh_tokens_are_random_and_stored_hashed() -> None:
    a, b = new_opaque_token(), new_opaque_token()
    assert a != b and len(a) >= 60
    assert hash_token(a) != a and len(hash_token(a)) == 64 and hash_token(a) == hash_token(a)


def test_access_token_round_trip_and_expiry() -> None:
    token = create_access_token("user-1", {"sid": "s1"})
    claims = decode_token(token, "access")
    assert (claims["sub"], claims["sid"], claims["typ"]) == ("user-1", "s1", "access")
    assert timedelta(minutes=14) < datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC) <= timedelta(minutes=15)


def test_tokens_must_be_the_right_kind_and_untampered() -> None:
    access = create_access_token("user-1", {"sid": "s1"})
    signup = create_signup_token("+8801712345678")
    with pytest.raises(TokenError):
        decode_token(signup, "access")  # a signup token is not a login
    with pytest.raises(TokenError):
        decode_token(access, "signup")
    with pytest.raises(TokenError):
        decode_token(access[:-3] + "abc", "access")
    with pytest.raises(TokenError):
        decode_token("garbage", "access")
    forged = jwt.encode(
        {"sub": "user-1", "typ": "access", "jti": "x", "exp": 9999999999},
        "other-secret-that-is-long-enough-32b",
        "HS256",
    )
    with pytest.raises(TokenError):
        decode_token(forged, "access")
    unsigned = jwt.encode(
        {"sub": "u", "typ": "access", "jti": "x", "exp": 9999999999}, None, "none"
    )
    with pytest.raises(TokenError):
        decode_token(unsigned, "access")


def test_expired_token_is_reported_separately() -> None:
    secret = get_settings().JWT_SECRET
    old = jwt.encode(
        {"sub": "u", "typ": "access", "jti": "x", "exp": datetime.now(UTC) - timedelta(seconds=5)},
        secret,
        "HS256",
    )
    with pytest.raises(TokenExpired):
        decode_token(old, "access")


def test_signup_token_lasts_ten_minutes() -> None:
    claims = decode_token(create_signup_token("+8801712345678"), "signup")
    left = datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert timedelta(minutes=9) < left <= timedelta(minutes=10)
    assert claims["sub"] == "+8801712345678"
