"""Business rules for search; the only place other modules may call.

Phase: 3
"""

import logging
import math
import uuid
from typing import Any

from app.core.money import format_tk
from app.integrations.search.base import SearchIndex, SearchQuery
from app.modules.catalog.service import CatalogService
from app.modules.search.schemas import (
    SearchHit,
    SearchPage,
    SuggestLink,
    SuggestOut,
    SuggestProduct,
)

logger = logging.getLogger("freya.search")
BATCH = 200
SUGGEST_MAX = 8


def _hit(doc: dict[str, Any]) -> SearchHit:
    price = int(doc["price_poisha"])
    compare = doc.get("compare_at_price_poisha")
    return SearchHit(
        id=uuid.UUID(doc["id"]),
        slug=doc["slug"],
        name=doc["name"],
        brand=doc.get("brand") or None,
        category_slug=doc["category"],
        category_name=doc.get("category_name", ""),
        subcategory=doc.get("subcategory"),
        seller_slug=doc.get("seller_slug", ""),
        seller_name=doc.get("seller_name", ""),
        price_poisha=price,
        price_display=format_tk(price),
        compare_at_price_poisha=compare,
        compare_at_display=format_tk(compare) if compare else None,
        discount_percent=round((compare - price) * 100 / compare) if compare else 0,
        rating_avg=float(doc["rating"]),
        rating_count=int(doc.get("rating_count", 0)),
        sold_count=int(doc["sold_count"]),
        in_stock=bool(doc["in_stock"]),
        default_variant_id=doc.get("default_variant_id"),
        is_medicine=bool(doc["is_medicine"]),
        needs_prescription=bool(doc.get("needs_prescription", False)),
        image_url=doc.get("image"),
        image_urls=list(doc.get("images", [])),
        tint=doc.get("tint", "sand"),
        return_days=int(doc.get("return_days", 7)),
        cod=bool(doc.get("cod", True)),
    )


class SearchService:
    """The only file other modules may import from this module."""

    def __init__(self, index: SearchIndex, catalog: CatalogService) -> None:
        self.index = index
        self.catalog = catalog

    async def _ensure_populated(self) -> None:
        """With the in-memory index a fresh process starts empty: fill it from the database once."""
        if await self.index.count() == 0:
            await self.reindex_all()

    async def search(self, query: SearchQuery) -> SearchPage:
        await self._ensure_populated()
        result = await self.index.search(query)
        return SearchPage(
            items=[_hit(d) for d in result.hits],
            total=result.total,
            page=query.page,
            pages=max(1, math.ceil(result.total / query.limit)),
            query=query.q,
        )

    async def suggest(self, text: str) -> SuggestOut:
        if not text.strip():
            return SuggestOut(products=[], categories=[], brands=[])
        await self._ensure_populated()
        result = await self.index.search(SearchQuery(q=text, limit=SUGGEST_MAX, sort="relevance"))
        products = [
            SuggestProduct(
                id=uuid.UUID(d["id"]),
                slug=d["slug"],
                name=d["name"],
                image_url=d.get("image"),
                price_poisha=d["price_poisha"],
                price_display=format_tk(d["price_poisha"]),
            )
            for d in result.hits
        ][:6]
        categories, brands = await self.catalog.suggest_taxonomy(text.strip())
        cats = [SuggestLink(name=c.name, slug=c.slug) for c in categories][
            : min(2, SUGGEST_MAX - len(products))
        ]
        left = SUGGEST_MAX - len(products) - len(cats)
        return SuggestOut(
            products=products,
            categories=cats,
            brands=[SuggestLink(name=b.name, slug=b.slug) for b in brands][: max(0, min(2, left))],
        )

    async def index_product(self, product_id: uuid.UUID) -> str:
        """Put one product in the index, or remove it when it is no longer public. Returns what happened."""
        document = await self.catalog.search_document(product_id)
        if document is None:
            await self.index.delete([str(product_id)])
            return "removed"
        await self.index.upsert([document])
        return "indexed"

    async def reindex_all(self) -> int:
        """Rebuild the whole index from the database (the nightly job). Returns how many products are searchable."""
        await self.index.setup()
        total = 0
        after: uuid.UUID | None = None
        while True:
            documents, gone, last = await self.catalog.search_documents_page(after, BATCH)
            if last is None:
                break
            await self.index.upsert(documents)
            await self.index.delete([str(i) for i in gone])
            total += len(documents)
            after = last
        logger.info("search reindex finished", extra={"products": total})
        return total
