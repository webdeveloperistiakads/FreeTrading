"""Business rules for search; the only place other modules may call.

Phase: 3
"""

from app.modules.search.repository import SearchRepository


class SearchService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: SearchRepository) -> None:
        self.repo = repo
