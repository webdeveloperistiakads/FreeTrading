"""S3 or Cloudflare R2 storage (MinIO locally).

Phase: 3
"""

from app.integrations.storage.base import Storage


class S3Storage(Storage):
    async def put(self, key: str, data: bytes, content_type: str) -> None:
        raise NotImplementedError("Phase 3")

    async def get_url(self, key: str) -> str:
        raise NotImplementedError("Phase 3")

    async def delete(self, key: str) -> None:
        raise NotImplementedError("Phase 3")
