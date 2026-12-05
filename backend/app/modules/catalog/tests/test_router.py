"""API tests for catalog: public endpoints, and the upload endpoints (success, 401, 403, 422).

Phase: 3
"""

import io
import uuid

import httpx
import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.storage import get_storage
from app.modules.catalog import events as catalog_events
from app.modules.catalog.images import SIZES, process_image
from tests.factories import create_category, create_product, create_seller

API = "/api/v1"


@pytest.fixture
async def shop(db_session: AsyncSession):  # type: ignore[no-untyped-def]
    catalog_events.register_event_handlers()
    seller = await create_seller(db_session, "shop-a")
    electronics = await create_category(db_session, "electronics", name="Electronics")
    audio = await create_category(db_session, "audio", name="Audio", parent_id=electronics)
    kettle = await create_product(
        db_session,
        seller_id=seller,
        category_id=electronics,
        name="Electric Kettle",
        price_poisha=115_000,
        sold_count=9,
    )
    buds = await create_product(
        db_session,
        seller_id=seller,
        category_id=audio,
        name="Earbuds",
        price_poisha=129_000,
        sold_count=3,
    )
    return {
        "seller": seller,
        "electronics": electronics,
        "audio": audio,
        "kettle": kettle,
        "buds": buds,
    }


# --------------------------------------------------------------------------- public reads (no login)
async def test_categories(db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]) -> None:
    response = await db_client.get(f"{API}/categories")
    assert response.status_code == 200 and response.headers["cache-control"] == "public, max-age=60"
    tree = response.json()
    assert tree[0]["slug"] == "electronics" and tree[0]["children"][0]["slug"] == "audio"
    detail = await db_client.get(f"{API}/categories/audio")
    assert detail.json()["breadcrumbs"] == [
        {"name": "Electronics", "slug": "electronics"},
        {"name": "Audio", "slug": "audio"},
    ]
    missing = await db_client.get(f"{API}/categories/nope")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "category_not_found"


async def test_product_list(db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]) -> None:
    body = (await db_client.get(f"{API}/products?sort=popular&limit=1")).json()
    assert [p["name"] for p in body["items"]] == ["Electric Kettle"] and body["next_cursor"]
    second = (
        await db_client.get(f"{API}/products?sort=popular&limit=1&cursor={body['next_cursor']}")
    ).json()
    assert [p["name"] for p in second["items"]] == ["Earbuds"] and second["next_cursor"] is None
    card = body["items"][0]
    assert (
        card["price_poisha"] == 115_000
        and card["price_display"] == "Tk 1,150"
        and card["seller_slug"] == "shop-a"
    )
    only = (await db_client.get(f"{API}/products?ids={shop['buds']}&ids={uuid.uuid4()}")).json()
    assert [p["name"] for p in only["items"]] == ["Earbuds"]
    filtered = (
        await db_client.get(f"{API}/products?category=audio&min_price=100000&max_price=200000")
    ).json()
    assert [p["name"] for p in filtered["items"]] == ["Earbuds"]


@pytest.mark.parametrize(
    "query",
    [
        "sort=cheapest",
        "limit=0",
        "limit=101",
        "min_price=-1",
        "rating=9",
        "cursor=%25%25%25&limit=5",
    ],
)
async def test_product_list_bad_input(
    db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID], query: str
) -> None:
    response = await db_client.get(f"{API}/products?{query}")
    assert response.status_code in (400, 422)
    assert response.json()["error"]["code"] in ("validation_error", "invalid_cursor")


async def test_product_page_related_and_brands(
    db_client: httpx.AsyncClient, shop: dict[str, uuid.UUID]
) -> None:
    page = await db_client.get(f"{API}/products/electric-kettle")
    assert page.status_code == 200
    body = page.json()
    assert body["variants"][0]["stock_available"] == 10 and body["seller"]["name"] == "Shop A"
    assert body["delivery"]["inside_dhaka"]["fee_poisha"] == 6000
    related = await db_client.get(f"{API}/products/{body['id']}/related")
    assert related.status_code == 200 and related.json() == []  # the only one in its category
    assert (await db_client.get(f"{API}/products/{uuid.uuid4()}/related")).status_code == 404
    assert (await db_client.get(f"{API}/products/not-a-product")).json()["error"][
        "code"
    ] == "product_not_found"
    assert (await db_client.get(f"{API}/products/{body['id']}/related?limit=0")).status_code == 422
    assert (await db_client.get(f"{API}/brands")).json() == []


async def test_archived_and_pending_products_are_never_public(
    db_client: httpx.AsyncClient, db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    for name, status in (("Old stock", "archived"), ("Waiting", "pending_review")):
        await create_product(
            db_session,
            seller_id=shop["seller"],
            category_id=shop["electronics"],
            name=name,
            status=status,
        )
    listed = [p["name"] for p in (await db_client.get(f"{API}/products?limit=50")).json()["items"]]
    assert sorted(listed) == ["Earbuds", "Electric Kettle"]
    assert (await db_client.get(f"{API}/products/old-stock")).status_code == 404
    assert (await db_client.get(f"{API}/products/waiting")).status_code == 404


# --------------------------------------------------------------------------- uploads
def png_bytes(size: tuple[int, int] = (1000, 500)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 80, 40)).save(out, format="PNG")
    return out.getvalue()


UPLOAD_BODY = {"content_type": "image/png", "size_bytes": 1234}


async def test_upload_endpoints_need_a_login_and_the_right_role(
    db_client: httpx.AsyncClient, customer_user: object, seller_user: object
) -> None:
    for path, body in (
        (f"{API}/uploads/image-url", UPLOAD_BODY),
        (f"{API}/uploads/confirm", {"key": "uploads/x/y.png"}),
    ):
        assert (await db_client.post(path, json=body)).status_code == 401
        customer = customer_user.client  # type: ignore[attr-defined]
        forbidden = await customer.post(path, json=body)
        assert forbidden.status_code == 403 and forbidden.json()["error"]["code"] == "forbidden"
    ok = await seller_user.client.post(f"{API}/uploads/image-url", json=UPLOAD_BODY)  # type: ignore[attr-defined]
    assert ok.status_code == 200


async def test_upload_validation(seller_user: object) -> None:
    client = seller_user.client  # type: ignore[attr-defined]
    for bad in (
        {"content_type": "image/gif", "size_bytes": 10},
        {"content_type": "application/pdf", "size_bytes": 10},
        {"content_type": "image/png", "size_bytes": 0},
        {"content_type": "image/png"},
    ):
        assert (await client.post(f"{API}/uploads/image-url", json=bad)).status_code == 422
    too_big = await client.post(
        f"{API}/uploads/image-url",
        json={"content_type": "image/png", "size_bytes": 6 * 1024 * 1024},
    )
    assert too_big.status_code == 400 and too_big.json()["error"]["code"] == "file_too_large"
    assert (await client.post(f"{API}/uploads/confirm", json={"key": "x"})).status_code == 422


async def test_upload_flow_end_to_end(
    seller_user: object, task_calls: dict[str, list[tuple[object, ...]]]
) -> None:
    client = seller_user.client  # type: ignore[attr-defined]
    user = seller_user.user  # type: ignore[attr-defined]
    link = (await client.post(f"{API}/uploads/image-url", json=UPLOAD_BODY)).json()
    assert link["method"] == "PUT" and link["headers"] == {"Content-Type": "image/png"}
    assert link["expires_in_seconds"] == 300 and link["max_bytes"] == 5 * 1024 * 1024
    assert link["key"].startswith(f"uploads/{user.id}/") and link["key"].endswith(".png")

    # Not uploaded yet.
    missing = await client.post(f"{API}/uploads/confirm", json={"key": link["key"]})
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "upload_not_found"

    await get_storage().put(link["key"], png_bytes(), "image/png")  # what the browser's PUT does
    confirmed = await client.post(
        f"{API}/uploads/confirm", json={"key": link["key"], "alt": "front"}
    )
    assert confirmed.status_code == 202 and confirmed.json()["status"] == "processing"
    assert confirmed.json()["main_key"] == confirmed.json()["base_key"] + "-800.webp"
    assert len(task_calls["images"]) == 1  # queued for the Celery worker


async def test_confirm_refuses_other_peoples_files_and_shop_attachments(
    seller_user: object, admin_user: object, shop: dict[str, uuid.UUID]
) -> None:
    seller = seller_user.client  # type: ignore[attr-defined]
    other_key = f"uploads/{uuid.uuid4()}/file.png"
    await get_storage().put(other_key, png_bytes(), "image/png")
    stolen = await seller.post(f"{API}/uploads/confirm", json={"key": other_key})
    assert stolen.status_code == 404  # looks like it does not exist
    mine = f"uploads/{seller_user.user.id}/a.png"  # type: ignore[attr-defined]
    await get_storage().put(mine, png_bytes(), "image/png")
    attach = await seller.post(
        f"{API}/uploads/confirm", json={"key": mine, "product_id": str(shop["kettle"])}
    )
    assert (
        attach.status_code == 403
    )  # only admins attach to products until the seller screens (Phase 5)
    admin = admin_user.client  # type: ignore[attr-defined]
    admin_key = f"uploads/{admin_user.user.id}/b.png"  # type: ignore[attr-defined]
    await get_storage().put(admin_key, png_bytes(), "image/png")
    assert (
        await admin.post(
            f"{API}/uploads/confirm", json={"key": admin_key, "product_id": str(shop["kettle"])}
        )
    ).status_code == 202
    assert (
        await admin.post(
            f"{API}/uploads/confirm", json={"key": admin_key, "product_id": str(uuid.uuid4())}
        )
    ).status_code == 404
    huge_key = f"uploads/{admin_user.user.id}/huge.png"  # type: ignore[attr-defined]
    await get_storage().put(huge_key, b"0" * (5 * 1024 * 1024 + 1), "image/png")
    huge = await admin.post(f"{API}/uploads/confirm", json={"key": huge_key})
    assert huge.status_code == 400 and huge.json()["error"]["code"] == "file_too_large"
    assert await get_storage().size(huge_key) is None  # deleted


async def test_dev_put_link_stores_the_file(db_client: httpx.AsyncClient) -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        await _dev_put_flow(db_client, folder)


async def _dev_put_flow(db_client: httpx.AsyncClient, tmp_path: str) -> None:
    from app.integrations.storage import set_storage
    from app.integrations.storage.local import LocalStorage

    set_storage(LocalStorage(str(tmp_path)))
    link = await LocalStorage(str(tmp_path)).presign_put("uploads/u/a.png", "image/png", 300)
    path = link.split("/api/v1", 1)[1]
    ok = await db_client.put(f"{API}{path}", content=png_bytes())
    assert ok.status_code == 204
    assert (await get_storage().size("uploads/u/a.png")) is not None
    assert (
        await db_client.put(f"{API}{path.replace('sig=', 'sig=00')}", content=b"x")
    ).status_code == 403
    expired = path.split("expires=")[0] + "expires=1&sig=" + path.split("sig=")[1]
    assert (await db_client.put(f"{API}{expired}", content=b"x")).status_code == 403


# --------------------------------------------------------------------------- pictures
def test_process_image_makes_three_webp_sizes_and_drops_metadata() -> None:
    from PIL import Image as PilImage

    source = PilImage.new("RGB", (2000, 1000), (10, 120, 200))
    exif = PilImage.Exif()
    exif[0x010F] = "SecretCameraMaker"
    out = io.BytesIO()
    source.save(out, format="JPEG", exif=exif)
    assert b"SecretCameraMaker" in out.getvalue()
    result = process_image(out.getvalue())
    assert (result.width, result.height) == (2000, 1000) and sorted(result.files) == list(SIZES)
    for width, blob in result.files.items():
        image = PilImage.open(io.BytesIO(blob))
        assert image.format == "WEBP" and image.size == (width, width // 2)
        assert b"SecretCameraMaker" not in blob and not image.getexif()


def test_small_pictures_are_not_blown_up_and_bad_files_are_refused() -> None:
    from app.modules.catalog.exceptions import InvalidImage

    small = process_image(png_bytes((200, 100)))
    assert {
        w: __import__("PIL.Image", fromlist=["x"]).open(io.BytesIO(b)).size[0]
        for w, b in small.files.items()
    } == {320: 200, 800: 200, 1600: 200}
    for junk in (b"not an image", b"%PDF-1.4 fake", b"", b"GIF89a" + b"0" * 50):
        with pytest.raises(InvalidImage):
            process_image(junk)
    gif = io.BytesIO()
    Image.new("RGB", (10, 10)).save(gif, format="GIF")
    with pytest.raises(InvalidImage):  # a real GIF is still not allowed
        process_image(gif.getvalue())
    renamed = png_bytes()  # a PNG with a .jpg name is judged by content, so it is fine
    assert process_image(renamed).width == 1000


async def test_process_uploaded_image_saves_files_and_attaches(
    db_session: AsyncSession, shop: dict[str, uuid.UUID]
) -> None:
    from app.modules.catalog.dependencies import build_catalog_service

    service = build_catalog_service(db_session)
    await get_storage().put("uploads/u/raw.png", png_bytes(), "image/png")
    assert (
        await service.process_uploaded_image(
            "uploads/u/raw.png", "images/abc", shop["kettle"], None, "kettle"
        )
        is True
    )
    storage = get_storage()
    assert await storage.get("uploads/u/raw.png") is None  # the raw upload is never kept
    for width in SIZES:
        assert await storage.size(f"images/abc-{width}.webp")
    detail = await service.get_product("electric-kettle")
    assert [i.alt for i in detail.images] == ["kettle"] and detail.images[0].width == 1000
    assert (
        await service.process_uploaded_image("uploads/u/gone.png", "images/zzz", None, None, "")
        is False
    )
    await get_storage().put("uploads/u/bad.png", b"not an image", "image/png")
    from app.modules.catalog.exceptions import InvalidImage

    with pytest.raises(InvalidImage):
        await service.process_uploaded_image("uploads/u/bad.png", "images/bad", None, None, "")
    assert await storage.get("uploads/u/bad.png") is None  # bad files are removed too
