"""Pictures uploaded in development are served by the API; demo pictures stay with the frontend."""

import uuid

import httpx
import pytest

from app.core.config import get_settings
from app.core.storage_urls import public_url
from app.integrations.storage import get_storage


async def test_uploaded_pictures_are_served(db_client: httpx.AsyncClient) -> None:
    key = f"images/{uuid.uuid4().hex}-320.webp"
    url = public_url(key)
    assert url is not None and url.endswith(f"/api/v1/uploads/dev-media/{key[7:]}")
    path = url.removeprefix(get_settings().API_BASE_URL)
    assert (await db_client.get(path)).status_code == 404
    await get_storage().put(key, b"RIFFpicture", "image/webp")
    r = await db_client.get(path)
    assert r.status_code == 200 and r.content == b"RIFFpicture"
    assert r.headers["content-type"] == "image/webp"
    # only pictures made by the image task: nothing else can be asked for
    for name in ("x.webp", "..%2Fprivate", "a" * 32 + "-320.pdf"):
        assert (await db_client.get(f"/api/v1/uploads/dev-media/{name}")).status_code in (404, 422)


def test_other_pictures_keep_their_address(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    demo = public_url("images/products/kettle-1.jpg")
    assert demo == f"{settings.FRONTEND_URL.rstrip('/')}/images/products/kettle-1.jpg"
    monkeypatch.setattr(settings, "CDN_BASE_URL", "https://cdn.test")
    key = "images/" + "a" * 32 + "-800.webp"
    assert public_url(key) == f"https://cdn.test/{key}"
