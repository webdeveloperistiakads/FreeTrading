"""Local disk storage for development.

Phase: 1
"""

import asyncio
from pathlib import Path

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

    async def get_url(self, key: str) -> str:
        return f"/media/{key}"

    async def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
