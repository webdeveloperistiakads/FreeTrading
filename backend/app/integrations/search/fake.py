"""In-memory search for development and tests: same behaviour as the Meilisearch settings.

Phase: 3

Words must all match. A word matches a document word when it is the same, is the start of it (the last
typed word only), is a synonym, or is within 1 typo (words of 5+ letters) or 2 typos (9+ letters).
"""

import json
import re
from pathlib import Path
from typing import Any

from app.integrations.search.base import SearchIndex, SearchQuery, SearchResult

SYNONYMS_FILE = Path(__file__).resolve().parents[2] / "modules" / "search" / "synonyms.json"
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text)]


def load_synonyms() -> dict[str, set[str]]:
    """word -> every word that means the same (both directions)."""
    groups: dict[str, set[str]] = {}
    for head, others in json.loads(SYNONYMS_FILE.read_text(encoding="utf-8")).items():
        family = {head, *others}
        for term in family:
            groups.setdefault(term, set()).update(family)
    singles: dict[str, set[str]] = {}
    for (
        term,
        family,
    ) in groups.items():  # multi word synonyms count by their words too ("power bank")
        for word in words(term):
            singles.setdefault(word, set()).update(w for f in family for w in words(f))
    return singles


def edit_distance(a: str, b: str, limit: int) -> int:
    """Typo count between two words (a swapped pair of letters counts as one, like Meilisearch).

    Returns limit + 1 as soon as it is clear the words differ by more than limit.
    """
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    rows = [list(range(len(b) + 1))]
    for i, ca in enumerate(a, 1):
        row = [i]
        for j, cb in enumerate(b, 1):
            best = min(rows[-1][j] + 1, row[j - 1] + 1, rows[-1][j - 1] + (ca != cb))
            if i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                best = min(best, rows[-2][j - 2] + 1)
            row.append(best)
        rows.append(row)
        if min(row) > limit and (len(rows) < 3 or min(rows[-2]) > limit):
            return limit + 1
    return rows[-1][-1]


def typos_allowed(word: str) -> int:
    return 2 if len(word) >= 9 else 1 if len(word) >= 5 else 0


class FakeSearchIndex(SearchIndex):
    def __init__(self) -> None:
        self.docs: dict[str, dict[str, Any]] = {}
        self.synonyms = load_synonyms()

    async def setup(self) -> None:
        return None

    async def upsert(self, documents: list[dict[str, Any]]) -> None:
        for doc in documents:
            self.docs[str(doc["id"])] = doc

    async def delete(self, ids: list[str]) -> None:
        for i in ids:
            self.docs.pop(str(i), None)

    async def count(self) -> int:
        return len(self.docs)

    async def clear(self) -> None:
        self.docs.clear()

    def _score(self, doc: dict[str, Any], terms: list[str]) -> float | None:
        name_words = set(words(doc["name"]))
        searchable = name_words | set(
            words(
                f"{doc.get('brand', '')} {doc.get('category_path', '')} {' '.join(doc.get('tags', []))}"
            )
        )
        total = 0.0
        for index, term in enumerate(terms):
            last = index == len(terms) - 1
            best = 0.0
            for candidate in {term, *self.synonyms.get(term, set())}:
                for word in searchable:
                    if word == candidate:
                        quality = 3.0 if candidate == term else 2.0
                    elif last and word.startswith(candidate) and len(candidate) >= 2:
                        quality = 2.0
                    elif candidate == term and edit_distance(
                        term, word, typos_allowed(term)
                    ) <= typos_allowed(term):
                        quality = 1.0
                    else:
                        continue
                    best = max(best, quality + (1.0 if word in name_words else 0.0))
            if best == 0:
                return None
            total += best
        return total

    @staticmethod
    def _passes(doc: dict[str, Any], q: SearchQuery) -> bool:
        checks = (
            q.category is None or q.category in doc.get("category_slugs", []),
            q.brand is None
            or doc.get("brand", "").lower() == q.brand.lower()
            or doc.get("brand", "").lower().replace(" ", "-") == q.brand.lower(),
            q.min_price_poisha is None or doc["price_poisha"] >= q.min_price_poisha,
            q.max_price_poisha is None or doc["price_poisha"] <= q.max_price_poisha,
            q.rating is None or doc["rating"] >= q.rating,
            q.in_stock is None or doc["in_stock"] is q.in_stock,
            q.is_medicine is None or doc["is_medicine"] is q.is_medicine,
            q.seller is None or doc.get("seller_slug") == q.seller,
            q.return_days is None or doc.get("return_days") == q.return_days,
        )
        return all(checks)

    async def search(self, query: SearchQuery) -> SearchResult:
        terms = words(query.q)
        scored: list[tuple[float, dict[str, Any]]] = []
        for doc in self.docs.values():
            if not self._passes(doc, query):
                continue
            score = 0.0 if not terms else self._score(doc, terms)
            if score is not None:
                scored.append((score, doc))
        order = {
            "relevance": lambda s: (-s[0], -s[1]["sold_count"], s[1]["id"]),
            "popular": lambda s: (-s[1]["sold_count"], s[1]["id"]),
            "newest": lambda s: (-s[1]["created_at"], s[1]["id"]),
            "price_asc": lambda s: (s[1]["price_poisha"], s[1]["id"]),
            "price_desc": lambda s: (-s[1]["price_poisha"], s[1]["id"]),
            "rating": lambda s: (-s[1]["rating"], s[1]["id"]),
        }[
            query.sort
            if query.sort in ("relevance", "popular", "newest", "price_asc", "price_desc", "rating")
            else "relevance"
        ]
        scored.sort(key=order)
        start = (max(1, query.page) - 1) * query.limit
        return SearchResult(
            hits=[d for _, d in scored[start : start + query.limit]], total=len(scored)
        )
