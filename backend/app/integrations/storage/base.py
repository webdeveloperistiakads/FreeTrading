"""Storage interface.

Phase: 3
"""

from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    async def put(self, key: str, data: bytes, content_type: str) -> None:
        """Store a file."""

    @abstractmethod
    async def get_url(self, key: str) -> str:
        """Return a URL for reading the file."""

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete a file."""
