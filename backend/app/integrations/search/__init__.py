"""Search engines and the factory.

Phase: 3
"""

from app.core.config import get_settings
from app.integrations.search.base import SearchIndex
from app.integrations.search.fake import FakeSearchIndex

_fake = FakeSearchIndex()
_override: SearchIndex | None = None


def set_search_index(index: SearchIndex | None) -> None:
    """For tests: use this index everywhere."""
    global _override
    _override = index


def reset_fake_index() -> None:
    global _fake
    _fake = FakeSearchIndex()


def get_search_index() -> SearchIndex:
    """SEARCH_PROVIDER=meili uses Meilisearch; anything else uses the in-memory index."""
    if _override is not None:
        return _override
    if get_settings().SEARCH_PROVIDER == "meili":
        from app.integrations.search.meili import MeiliSearchIndex

        return MeiliSearchIndex()
    return _fake
