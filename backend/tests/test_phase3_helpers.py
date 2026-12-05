"""Small helpers added in Phase 3: money text, keyset cursors, cache remember, storage and image links."""

import io
import tempfile
import uuid
from contextlib import asynccontextmanager

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import get_json, remember
from app.core.errors import AppError
from app.core.money import format_tk
from app.core.pagination import decode_keyset, encode_keyset
from app.core.storage_urls import public_url, sign_local_upload, verify_local_upload
from app.integrations.storage import get_storage, set_storage
from app.integrations.storage.local import LocalStorage
from app.integrations.storage.s3 import S3Storage
from app.workers.tasks import images as image_tasks
from tests.factories import create_category, create_product, create_seller


def test_format_tk() -> None:
    assert format_tk(125_000) == "Tk 1,250"
    assert format_tk(125_050) == "Tk 1,250.50"
    assert (
        format_tk(0) == "Tk 0"
        and format_tk(-5_000) == "-Tk 50"
        and format_tk(100_000_000) == "Tk 1,000,000"
    )


def test_keyset_cursor_round_trip_and_garbage() -> None:
    cursor = encode_keyset(115000, "abc")
    assert decode_keyset(cursor) == ("115000", "abc")
    assert decode_keyset(encode_keyset("2026-11-25T10:00:00+00:00", "x"))[0].startswith(
        "2026-11-25"
    )
    for bad in ("%%%", "e30=", "bm90LWpzb24="):
        with pytest.raises(AppError) as caught:
            decode_keyset(bad)
        assert caught.value.code == "invalid_cursor"


async def test_remember_builds_once_then_serves_the_cache() -> None:
    calls = []

    async def build() -> list[int]:
        calls.append(1)
        return [1, 2, 3]

    assert await remember("t:key", 60, build, list[int]) == [1, 2, 3]
    assert await remember("t:key", 60, build, list[int]) == [1, 2, 3]
    assert len(calls) == 1 and await get_json("t:key") == [1, 2, 3]


def test_public_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    assert public_url(None) is None and public_url("") is None
    assert (
        public_url("images/a.jpg") == "http://localhost:3000/images/a.jpg"
    )  # the site's own files in development
    assert public_url("/images/a.jpg") == "http://localhost:3000/images/a.jpg"
    assert public_url("https://cdn.example.com/x.jpg") == "https://cdn.example.com/x.jpg"
    from app.core.config import get_settings

    monkeypatch.setenv("CDN_BASE_URL", "https://cdn.freya.test/")
    get_settings.cache_clear()
    try:
        assert public_url("images/a.jpg") == "https://cdn.freya.test/images/a.jpg"
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_local_upload_links_are_signed_and_expire() -> None:
    link = sign_local_upload("uploads/u/a.png", "image/png", 300)
    query = dict(p.split("=") for p in link.split("?")[1].split("&"))
    assert verify_local_upload("uploads/u/a.png", "image/png", int(query["expires"]), query["sig"])
    assert not verify_local_upload(
        "uploads/u/other.png", "image/png", int(query["expires"]), query["sig"]
    )
    assert not verify_local_upload(
        "uploads/u/a.png", "image/jpeg", int(query["expires"]), query["sig"]
    )
    assert not verify_local_upload("uploads/u/a.png", "image/png", 1, query["sig"])


async def test_local_storage_round_trip() -> None:
    with tempfile.TemporaryDirectory() as folder:
        storage = LocalStorage(folder)
        assert await storage.get("a/b.txt") is None and await storage.size("a/b.txt") is None
        await storage.put("a/b.txt", b"hello", "text/plain")
        assert await storage.get("a/b.txt") == b"hello" and await storage.size("a/b.txt") == 5
        assert (await storage.get_url("a/b.txt")).endswith("/media/a/b.txt")
        await storage.delete("a/b.txt")
        await storage.delete("a/b.txt")  # twice is fine
        assert await storage.get("a/b.txt") is None
        with pytest.raises(ValueError):
            await storage.put("../escape.txt", b"x", "text/plain")


async def test_s3_presigned_put_link_is_made_without_any_network() -> None:
    storage = S3Storage()
    link = await storage.presign_put("uploads/u/a.png", "image/png", 300)
    assert "uploads/u/a.png" in link and "X-Amz-Signature=" in link and "X-Amz-Expires=300" in link
    assert (await storage.get_url("images/a.jpg")).endswith("/images/a.jpg")


def test_storage_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    set_storage(None)
    assert isinstance(get_storage(), LocalStorage)
    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    get_settings.cache_clear()
    try:
        assert isinstance(get_storage(), S3Storage)
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


@asynccontextmanager
async def _session(db_session: AsyncSession):  # type: ignore[no-untyped-def]
    yield db_session


async def test_image_task_processes_and_survives_bad_files(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(image_tasks, "task_session", lambda: _session(db_session))
    seller = await create_seller(db_session, "s")
    category = await create_category(db_session, "c")
    product = await create_product(db_session, seller_id=seller, category_id=category, name="Thing")
    out = io.BytesIO()
    Image.new("RGB", (900, 600), "red").save(out, format="JPEG")
    storage = get_storage()
    await storage.put("uploads/u/ok.jpg", out.getvalue(), "image/jpeg")
    assert (
        await image_tasks.run_process("uploads/u/ok.jpg", "images/t1", str(product), None, "thing")
        is True
    )
    assert await storage.size("images/t1-800.webp")
    await storage.put("uploads/u/bad.jpg", b"nope", "image/jpeg")
    assert await image_tasks.run_process("uploads/u/bad.jpg", "images/t2", None, None, "") is False
    assert (
        await image_tasks.run_process("uploads/u/missing.jpg", "images/t3", None, None, "") is False
    )
    assert uuid.UUID(str(product))
