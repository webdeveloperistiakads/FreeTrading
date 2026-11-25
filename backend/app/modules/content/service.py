"""Business rules for content; the only place other modules may call.

Phase: 3
"""

from app.modules.content.repository import ContentRepository


class ContentService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: ContentRepository) -> None:
        self.repo = repo
