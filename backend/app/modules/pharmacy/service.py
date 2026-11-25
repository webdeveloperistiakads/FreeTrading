"""Business rules for pharmacy; the only place other modules may call.

Phase: 7
"""

from app.modules.pharmacy.repository import PharmacyRepository


class PharmacyService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: PharmacyRepository) -> None:
        self.repo = repo
