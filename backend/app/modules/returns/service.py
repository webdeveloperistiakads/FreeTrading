"""Business rules for returns; the only place other modules may call.

Phase: 7
"""

from app.modules.returns.repository import ReturnsRepository


class ReturnsService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: ReturnsRepository) -> None:
        self.repo = repo
