"""Search engine and its factory.

Phase: 1
"""

from app.integrations.search.meili import MeiliClient


def get_search_client() -> MeiliClient:
    return MeiliClient()
