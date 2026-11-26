"""Storage interface: put, get, delete, signed upload link, public URL.

Phase: 3
"""

from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    async def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store a file."""

    @abstractmethod
    async def get(self, key: str) -> bytes | None:
        """Read a file, or None when it does not exist."""

    @abstractmethod
    async def size(self, key: str) -> int | None:
        """Size of a stored file in bytes, or None when it does not exist."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a file (no error when it is already gone)."""

    @abstractmethod
    async def presign_put(self, key: str, content_type: str, expires_seconds: int) -> str:
        """A link the browser can PUT the file to, valid for expires_seconds."""

    @abstractmethod
    async def get_url(self, key: str) -> str:
        """A URL for reading the file."""

    @abstractmethod
    async def presign_get(self, key: str, expires_seconds: int, filename: str) -> str:
        """A link that downloads a private file, valid for expires_seconds."""
