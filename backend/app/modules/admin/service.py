"""Business rules for admin; the only place other modules may call.

Phase: 6
"""

from app.modules.admin.repository import AdminRepository


class AdminService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: AdminRepository) -> None:
        self.repo = repo
