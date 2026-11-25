"""Business rules for auth; the only place other modules may call.

Phase: 2
"""

from app.modules.auth.repository import AuthRepository


class AuthService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: AuthRepository) -> None:
        self.repo = repo
