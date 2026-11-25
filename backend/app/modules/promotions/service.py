"""Business rules for promotions; the only place other modules may call.

Phase: 3
"""

from app.modules.promotions.repository import PromotionsRepository


class PromotionsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PromotionsRepository) -> None:
        self.repo = repo
