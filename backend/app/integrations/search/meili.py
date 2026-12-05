"""Meilisearch: the real search engine (typo tolerance, synonyms, filters, sorting).

Phase: 3
"""

import json
from typing import Any

from meilisearch_python_sdk import AsyncClient
from meilisearch_python_sdk.models.settings import MeilisearchSettings, TypoTolerance

from app.core.config import get_settings
from app.integrations.search.base import SearchIndex, SearchQuery, SearchResult
from app.integrations.search.fake import SYNONYMS_FILE

SORT_MAP = {
    "popular": ["sold_count:desc"],
    "newest": ["created_at:desc"],
    "price_asc": ["price_poisha:asc"],
    "price_desc": ["price_poisha:desc"],
    "rating": ["rating:desc"],
}


def _quote(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


class MeiliSearchIndex(SearchIndex):
    def __init__(self) -> None:
        s = get_settings()
        self.uid = s.SEARCH_INDEX_NAME
        self.client = AsyncClient(s.MEILI_URL, s.MEILI_MASTER_KEY)

    async def setup(self) -> None:
        index = await self.client.create_index(self.uid, primary_key="id")
        synonyms = json.loads(SYNONYMS_FILE.read_text(encoding="utf-8"))
        full = {
            term: [t for t in {head, *others} if t != term]
            for head, others in synonyms.items()
            for term in {head, *others}
        }
        await index.update_settings(
            MeilisearchSettings(
                searchable_attributes=["name", "brand", "category_path", "tags"],
                filterable_attributes=[
                    "category_slugs",
                    "brand",
                    "price_poisha",
                    "rating",
                    "in_stock",
                    "is_medicine",
                    "seller_slug",
                    "return_days",
                ],
                sortable_attributes=["price_poisha", "rating", "sold_count", "created_at"],
                synonyms=full,
                typo_tolerance=TypoTolerance(enabled=True),
            )
        )

    async def upsert(self, documents: list[dict[str, Any]]) -> None:
        if documents:
            await self.client.index(self.uid).add_documents(documents)

    async def delete(self, ids: list[str]) -> None:
        if ids:
            await self.client.index(self.uid).delete_documents(ids)

    async def count(self) -> int:
        stats = await self.client.index(self.uid).get_stats()
        return int(stats.number_of_documents)

    async def clear(self) -> None:
        await self.client.index(self.uid).delete_all_documents()

    async def search(self, query: SearchQuery) -> SearchResult:
        filters: list[str] = []
        if query.category:
            filters.append(f"category_slugs = {_quote(query.category)}")
        if query.brand:
            filters.append(f"brand = {_quote(query.brand)}")
        if query.min_price_poisha is not None:
            filters.append(f"price_poisha >= {int(query.min_price_poisha)}")
        if query.max_price_poisha is not None:
            filters.append(f"price_poisha <= {int(query.max_price_poisha)}")
        if query.rating is not None:
            filters.append(f"rating >= {float(query.rating)}")
        if query.in_stock is not None:
            filters.append(f"in_stock = {str(query.in_stock).lower()}")
        if query.is_medicine is not None:
            filters.append(f"is_medicine = {str(query.is_medicine).lower()}")
        if query.seller:
            filters.append(f"seller_slug = {_quote(query.seller)}")
        if query.return_days is not None:
            filters.append(f"return_days = {int(query.return_days)}")
        result = await self.client.index(self.uid).search(
            query.q,
            filter=filters or None,  # type: ignore[arg-type]
            sort=SORT_MAP.get(query.sort),
            page=max(1, query.page),
            hits_per_page=query.limit,
        )
        return SearchResult(hits=list(result.hits), total=int(result.total_hits or 0))
