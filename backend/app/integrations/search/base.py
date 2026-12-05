"""SearchIndex interface: put products in, search and suggest.

Phase: 3
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

SORTS = ("relevance", "popular", "newest", "price_asc", "price_desc", "rating")


@dataclass
class SearchQuery:
    q: str = ""
    category: str | None = None
    brand: str | None = None
    min_price_poisha: int | None = None
    max_price_poisha: int | None = None
    rating: float | None = None
    in_stock: bool | None = None
    is_medicine: bool | None = None
    seller: str | None = None
    return_days: int | None = None
    sort: str = "relevance"
    page: int = 1
    limit: int = 20


@dataclass
class SearchResult:
    hits: list[dict[str, Any]]
    total: int


class SearchIndex(ABC):
    @abstractmethod
    async def setup(self) -> None:
        """Create the index and its settings (safe to call again)."""

    @abstractmethod
    async def upsert(self, documents: list[dict[str, Any]]) -> None:
        """Add or replace products."""

    @abstractmethod
    async def delete(self, ids: list[str]) -> None:
        """Remove products."""

    @abstractmethod
    async def search(self, query: SearchQuery) -> SearchResult:
        """Products matching the words (typos allowed) and filters."""

    @abstractmethod
    async def count(self) -> int:
        """How many products are in the index."""

    @abstractmethod
    async def clear(self) -> None:
        """Remove everything (before a full reindex)."""
