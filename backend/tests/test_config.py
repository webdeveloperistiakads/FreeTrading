import pytest
from pydantic import ValidationError

from app.core.company import CompanySettings
from app.core.config import Settings
from tests.factories.settings import GATEWAY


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
        Settings(
            _env_file=None,
            ENV="production",
            DEV_FIXED_OTP="123456",
            JWT_SECRET="x" * 40,
            STAFF_SECRET_KEY="s" * 40,
            ADMIN_GATE_KEY="g" * 40,
        )


def test_placeholder_jwt_secret_is_refused_outside_development() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENV="staging")


@pytest.mark.parametrize(
    "unsafe",
    [
        {"JWT_SECRET": "short"},
        {"STAFF_SECRET_KEY": ""},
        {"ADMIN_GATE_KEY": ""},
        {"ADMIN_GATE_KEY": "freya-local-admin-gate-only"},
        {"COOKIE_SECURE": False},
        {"CSRF_ENABLED": False},
        {"CORS_ORIGINS": "*"},
        {"STORAGE_BACKEND": "local"},
    ],
)
def test_unsafe_production_settings_are_refused(unsafe: dict[str, object]) -> None:
    safe = {
        "ENV": "production",
        "JWT_SECRET": "x" * 40,
        "STAFF_SECRET_KEY": "s" * 40,
        "ADMIN_GATE_KEY": "g" * 40,
        "COOKIE_SECURE": True,
        "COURIERS_MODE": "live",
        "STORAGE_BACKEND": "s3",
        **GATEWAY,
    }
    Settings(_env_file=None, **safe)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**safe, **unsafe})


def test_env_example_loads_and_names_only_known_settings() -> None:
    from pathlib import Path

    example = Path(__file__).parent.parent / ".env.example"
    keys = {
        line.split("=", 1)[0]
        for line in example.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    }
    assert keys <= set(Settings.model_fields) | set(CompanySettings.model_fields)
    Settings(_env_file=example)


def test_the_production_example_names_known_settings_and_loads_once_filled() -> None:
    from pathlib import Path

    example = Path(__file__).parent.parent / ".env.production.example"
    keys = {
        line.split("=", 1)[0]
        for line in example.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    }
    only_for_containers = {"API_IMAGE", "WORKER_IMAGE", "WEB_CONCURRENCY", "CELERY_CONCURRENCY"}
    known = set(Settings.model_fields) | set(CompanySettings.model_fields)
    assert keys - only_for_containers <= known
    with pytest.raises(ValidationError):
        Settings(_env_file=example)  # the placeholder secret is refused
    for env in ("staging", "production"):
        Settings(
            _env_file=example,
            ENV=env,
            JWT_SECRET="x" * 48,
            STAFF_SECRET_KEY="s" * 48,
            ADMIN_GATE_KEY="g" * 48,
            SERVER_RENDER_KEY="k" * 32,
            **GATEWAY,
        )


def test_site_url_is_the_one_place_for_the_domain() -> None:
    settings = Settings(SITE_URL="https://www.example.org/", EMAIL_FROM="")
    assert settings.SITE_URL == "https://www.example.org"
    assert settings.site_domain == "example.org"
    assert settings.email_from == "no-reply@example.org"
    assert settings.site_link("/track") == "https://www.example.org/track"
    assert Settings(EMAIL_FROM="shop@example.org").email_from == "shop@example.org"
    with pytest.raises(ValidationError):
        Settings(SITE_URL="example.org")
