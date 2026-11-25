"""Business rules for support; the only place other modules may call.

Phase: 7
"""

from app.modules.support.repository import SupportRepository


class SupportService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: SupportRepository) -> None:
        self.repo = repo
