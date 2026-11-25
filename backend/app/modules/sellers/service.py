"""Business rules for sellers; the only place other modules may call.

Phase: 5
"""

from app.modules.sellers.repository import SellersRepository


class SellersService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: SellersRepository) -> None:
        self.repo = repo
