"""Authenticator codes, the setup picture and the password rules of staff.

Phase: admin 2
"""

import base64
from datetime import UTC, datetime

import pytest

from app.core import qr, totp
from app.core.config import get_settings
from app.core.password_rules import common_passwords, password_problem
from app.core.security import generate_otp

# RFC 6238 appendix B, SHA-1, the last six digits
RFC_SECRET = base64.b32encode(b"12345678901234567890").decode()


@pytest.mark.parametrize(
    ("seconds", "code"),
    [(59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")],
)
def test_codes_match_the_published_ones(seconds: int, code: str) -> None:
    assert totp.code_at(RFC_SECRET, seconds // 30) == code


def test_one_step_either_side_and_each_code_once() -> None:
    now = datetime(2026, 12, 3, 12, 0, 10, tzinfo=UTC)
    step = totp.step_of(now)
    secret = totp.new_secret()
    for offset in (-1, 0, 1):
        assert totp.matching_step(secret, totp.code_at(secret, step + offset), now, None) == (
            step + offset
        )
    for offset in (-2, 2):
        assert totp.matching_step(secret, totp.code_at(secret, step + offset), now, None) is None
    assert totp.matching_step(secret, totp.code_at(secret, step), now, step) is None
    assert totp.matching_step(secret, totp.code_at(secret, step - 1), now, step) is None
    for nonsense in ("", "12345", "abcdef", "1234567"):
        assert totp.matching_step(secret, nonsense, now, None) is None


def test_secrets_are_locked_away_and_recovery_codes_are_hashed() -> None:
    secret = totp.new_secret()
    stored = totp.encrypt_secret(secret)
    assert secret not in stored and totp.decrypt_secret(stored) == secret
    codes = totp.new_recovery_codes()
    assert len(codes) == len(set(codes)) == 10
    assert totp.recovery_hash(codes[0]) == totp.recovery_hash(codes[0].upper().replace("-", " "))
    assert codes[0].replace("-", "") not in totp.recovery_hash(codes[0])


@pytest.mark.parametrize("env", ["staging", "production"])
def test_the_fixed_development_code_is_dead_outside_development(
    monkeypatch: pytest.MonkeyPatch, env: str
) -> None:
    monkeypatch.setattr(get_settings(), "DEV_FIXED_OTP", "123456")
    assert generate_otp() == "123456"
    monkeypatch.setattr(get_settings(), "ENV", env)
    assert len({generate_otp() for _ in range(20)}) > 1


def test_password_rules() -> None:
    assert len(common_passwords()) >= 10_000
    who = {"name": "Rahim Uddin Ahmed", "email": "rahim.uddin@example.com"}
    assert password_problem("correct-horse-battery", **who) is None
    for bad in (
        "short-one1",
        "password1234",
        "Password@2026",
        "qwertyuiop12",
        "bangladesh123",
        "aaaaaaaaaaaaaa",
        "abababababab",
        "rahim uddin ahmed",
        "RahimUddinAhmed",
        "Rahim.Uddin@example.com",
        "x" * 129,
    ):
        assert password_problem(bad, **who), bad


# ------------------------------------------------------------------ the setup picture
def test_reed_solomon_and_format_bits_match_the_standard() -> None:
    data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
    assert qr.error_correction(data, 10) == [196, 35, 39, 119, 235, 215, 231, 226, 93, 23]
    assert [f"{qr.format_bits(m):015b}" for m in (0, 1, 7)] == [
        "101010000010010",
        "101000100100101",
        "100101010100000",
    ]
    assert f"{qr.version_bits(7):018b}" == "000111110010010100"


def read_back(dark: list[list[bool]]) -> str:
    """Reads a code made by this writer the way a scanner would, without error correction."""
    size = len(dark)
    version = (size - 17) // 4
    around = [(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(7, 8)]
    around += [(14 - i, 8) for i in range(9, 15)]
    bits = sum(1 << i for i, (x, y) in enumerate(around) if dark[y][x])
    mask = next(m for m in range(8) if qr.format_bits(m) == bits)
    grid = qr._Grid(version)
    stream = "".join(
        "1" if dark[y][x] != qr.MASKS[mask](x, y) else "0" for x, y in grid.data_cells()
    )
    ecc, blocks, total, _ = qr.VERSIONS[version]
    words = [int(stream[i * 8 : i * 8 + 8], 2) for i in range(total)]
    short, long_from = total // blocks - ecc, blocks - total % blocks
    split: list[list[int]] = [[] for _ in range(blocks)]
    at = 0
    for i in range(short + 1):
        for b in range(blocks):
            if i < short or b >= long_from:
                split[b].append(words[at])
                at += 1
    for b, block in enumerate(split):  # the correction bytes belong to their data
        assert [words[at + i * blocks + b] for i in range(ecc)] == qr.error_correction(block, ecc)
    text = "".join(f"{w:08b}" for block in split for w in block)
    count_bits = 8 if version < 10 else 16
    length = int(text[4 : 4 + count_bits], 2)
    start = 4 + count_bits
    return bytes(int(text[start + i * 8 : start + i * 8 + 8], 2) for i in range(length)).decode()


@pytest.mark.parametrize("length", [1, 14, 15, 60, 106, 120, 154, 180, 213])
def test_the_picture_holds_the_text(length: int) -> None:
    text = ("otpauth://totp/Freya:someone@example.com?secret=ABCDEFGH" * 5)[:length]
    assert read_back(qr.matrix(text)) == text


def test_the_setup_picture_of_the_longest_account() -> None:
    uri = totp.otpauth_uri(totp.new_secret(), "a" * 200 + "@example.com")
    assert qr.svg_data_uri(uri).startswith("data:image/svg+xml;base64,")
    with pytest.raises(ValueError, match="too long"):
        qr.matrix("x" * 300)
