"""The website's server is never rate limited while it builds pages; everybody else still is."""

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import LOCAL_RENDER_KEY, Settings, get_settings
from tests.factories.settings import GATEWAY

HEADER = "X-Freya-Server-Key"
URLS = ("/api/v1/search?q=lamp", "/api/v1/search/suggest?q=lamp")


async def test_the_site_server_is_not_limited(db_client: httpx.AsyncClient) -> None:
    key = {HEADER: get_settings().server_render_key}
    for n in range(80):
        r = await db_client.get(URLS[n % 2], headers=key)
        assert r.status_code == 200, f"request {n}: {r.status_code}"


@pytest.mark.parametrize("headers", [{}, {HEADER: ""}, {HEADER: "wrong-key"}])
async def test_visitors_still_are(db_client: httpx.AsyncClient, headers: dict[str, str]) -> None:
    codes = [(await db_client.get(URLS[0], headers=headers)).status_code for _ in range(31)]
    assert codes.count(200) == 30 and codes[-1] == 429


async def test_outside_development_only_a_set_key_counts(
    db_client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ENV", "production")
    headers = {HEADER: LOCAL_RENDER_KEY}
    codes = [(await db_client.get(URLS[0], headers=headers)).status_code for _ in range(31)]
    assert codes[-1] == 429


def test_settings_refuse_a_weak_key() -> None:
    live = {
        "ENV": "production",
        "JWT_SECRET": "x" * 40,
        "COURIERS_MODE": "live",
        "COOKIE_SECURE": True,
        "STORAGE_BACKEND": "s3",
        "STAFF_SECRET_KEY": "t" * 40,
        "ADMIN_GATE_KEY": "g" * 40,
        **GATEWAY,
    }
    assert Settings(**live, SERVER_RENDER_KEY="").server_render_key == ""
    assert Settings(**live, SERVER_RENDER_KEY="k" * 32).server_render_key == "k" * 32
    for weak in ("short", LOCAL_RENDER_KEY):
        with pytest.raises(ValidationError):
            Settings(**live, SERVER_RENDER_KEY=weak)
    assert Settings(ENV="development").server_render_key == LOCAL_RENDER_KEY
