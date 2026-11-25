"""Business rules for catalog; the only place other modules may call.

Phase: 3
"""

from app.modules.catalog.repository import CatalogRepository


class CatalogService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: CatalogRepository) -> None:
        self.repo = repo
