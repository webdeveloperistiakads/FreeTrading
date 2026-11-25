"""Business rules for ledger; the only place other modules may call.

Phase: 6
"""

from app.modules.ledger.repository import LedgerRepository


class LedgerService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: LedgerRepository) -> None:
        self.repo = repo
