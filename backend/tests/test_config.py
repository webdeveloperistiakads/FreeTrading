import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_defaults_match_the_plan() -> None:
    s = Settings(_env_file=None)
    assert s.API_PORT == 8010
    assert (s.INSIDE_DHAKA_FEE_POISHA, s.OUTSIDE_DHAKA_FEE_POISHA) == (6000, 12000)
    assert s.CORS_ORIGINS == ["http://localhost:3000"]


def test_cors_origins_split_on_commas() -> None:
    s = Settings(_env_file=None, CORS_ORIGINS="https://a.example, https://b.example")
    assert s.CORS_ORIGINS == ["https://a.example", "https://b.example"]


def test_dev_fixed_otp_is_refused_outside_development() -> None:
    Settings(_env_file=None, DEV_FIXED_OTP="123456")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENV="production", DEV_FIXED_OTP="123456", JWT_SECRET="x" * 40)


def test_placeholder_jwt_secret_is_refused_outside_development() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENV="staging")


def test_env_example_loads_and_names_only_known_settings() -> None:
    from pathlib import Path

    example = Path(__file__).parent.parent / ".env.example"
    keys = {
        line.split("=", 1)[0]
        for line in example.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    }
    assert keys <= set(Settings.model_fields)
    Settings(_env_file=example)
