"""In-memory storage for tests.

Phase: 3
"""

from app.integrations.storage.base import Storage


class MemoryStorage(Storage):
    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.files[key] = (data, content_type)

    async def get(self, key: str) -> bytes | None:
        item = self.files.get(key)
        return item[0] if item else None

    async def size(self, key: str) -> int | None:
        item = self.files.get(key)
        return len(item[0]) if item else None

    async def delete(self, key: str) -> None:
        self.files.pop(key, None)

    async def presign_put(self, key: str, content_type: str, expires_seconds: int) -> str:
        return f"memory://upload/{key}?type={content_type}&expires={expires_seconds}"

    async def get_url(self, key: str) -> str:
        return f"memory://{key}"

    async def presign_get(self, key: str, expires_seconds: int, filename: str) -> str:
        return f"memory://download/{key}?expires={expires_seconds}&name={filename}"
