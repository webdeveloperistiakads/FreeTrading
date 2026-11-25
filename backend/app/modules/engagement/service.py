"""Business rules for engagement; the only place other modules may call.

Phase: 7
"""

from app.modules.engagement.repository import EngagementRepository


class EngagementService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: EngagementRepository) -> None:
        self.repo = repo
