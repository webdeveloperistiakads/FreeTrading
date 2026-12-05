"""Private files people send us: prescriptions, return photos, support attachments.

Phase: 7

The browser PUTs the file straight to private storage with a signed link. When it is handed in, the
file is checked by its content (never its name), a picture is re-drawn so that camera and place
data are dropped, and it is moved to a new name: the upload link, which still works for a few
minutes, can then no longer change what we accepted. Reading is only through 5 minute links.
"""

import io
import uuid

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.storage import get_storage

PICTURES = ("image/jpeg", "image/png")
DOCUMENTS = ("image/jpeg", "image/png", "application/pdf")
_EXT = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}
_MAGIC = {"jpg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "pdf": b"%PDF-"}
MAX_SIDE = 2400
MAX_PIXELS = 40_000_000


class InvalidFile(AppError):
    def __init__(self, message: str = "That file cannot be used. Upload it again.") -> None:
        super().__init__("invalid_file", message, 400)


class FileLink(BaseModel):
    upload_url: str
    key: str
    headers: dict[str, str]
    expires_in_seconds: int
    max_bytes: int


async def upload_link(
    prefix: str, content_type: str, size_bytes: int, max_bytes: int, allowed: tuple[str, ...]
) -> FileLink:
    """A signed link to put one new file under `prefix` (which must start with private/)."""
    if content_type not in allowed:
        raise InvalidFile("That kind of file is not accepted.")
    if size_bytes > max_bytes:
        raise InvalidFile(f"The file is bigger than {max_bytes // (1024 * 1024)} MB.")
    seconds = get_settings().SIGNED_URL_SECONDS
    key = f"{prefix}new/{uuid.uuid4().hex}.{_EXT[content_type]}"
    url = await get_storage().presign_put(key, content_type, seconds)
    return FileLink(
        upload_url=url,
        key=key,
        headers={"Content-Type": content_type},
        expires_in_seconds=seconds,
        max_bytes=max_bytes,
    )


def _redraw(data: bytes, kind: str) -> bytes:
    """The picture again from its pixels: no EXIF, no GPS, no comments."""
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.load()
            image = ImageOps.exif_transpose(probe).convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise InvalidFile("That picture cannot be opened.") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    if kind == "jpg":
        image.save(out, format="JPEG", quality=88)
    else:
        image.save(out, format="PNG")
    return out.getvalue()


async def accept_upload(prefix: str, key: str, max_bytes: int) -> str:
    """Check a file the caller uploaded under their own prefix and keep it. Returns the new key."""
    if not key.startswith(f"{prefix}new/") or ".." in key:
        raise InvalidFile("Upload the file first.")
    storage = get_storage()
    size = await storage.size(key)
    if size is None:
        raise InvalidFile("Upload the file first.")
    kind = key.rsplit(".", 1)[-1]
    data = await storage.get(key) or b""
    if size > max_bytes or kind not in _MAGIC or not data.startswith(_MAGIC[kind]):
        await storage.delete(key)
        raise InvalidFile
    content_type = next(t for t, e in _EXT.items() if e == kind)
    if kind != "pdf":
        data = _redraw(data, kind)
    kept = f"{prefix}{uuid.uuid4().hex}.{kind}"
    await storage.put(kept, data, content_type)
    await storage.delete(key)
    return kept


async def signed_link(key: str, name: str) -> str:
    ext = key.rsplit(".", 1)[-1]
    return await get_storage().presign_get(key, get_settings().SIGNED_URL_SECONDS, f"{name}.{ext}")
