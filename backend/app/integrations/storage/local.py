"""Local disk storage for development (no MinIO needed).

Phase: 3

Uploads go to the API itself: presign_put returns a signed link to PUT /api/v1/uploads/dev-put/{key}
(see app/core/storage_urls.py), which writes the file here.
"""

import asyncio
from pathlib import Path

from app.core.config import get_settings
from app.core.storage_urls import sign_local_download, sign_local_upload
from app.integrations.storage.base import Storage


class LocalStorage(Storage):
    def __init__(self, root: str = "media") -> None:
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError("invalid storage key")
        return path

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(path.write_bytes, data)

    async def get(self, key: str) -> bytes | None:
        path = self._path(key)
        return await asyncio.to_thread(path.read_bytes) if path.is_file() else None

    async def size(self, key: str) -> int | None:
        path = self._path(key)
        return path.stat().st_size if path.is_file() else None

    async def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    async def presign_put(self, key: str, content_type: str, expires_seconds: int) -> str:
        return sign_local_upload(key, content_type, expires_seconds)

    async def get_url(self, key: str) -> str:
        return f"{get_settings().API_BASE_URL}/media/{key}"

    async def presign_get(self, key: str, expires_seconds: int, filename: str) -> str:
        return sign_local_download(key, filename, expires_seconds)
