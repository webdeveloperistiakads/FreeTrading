"""Business rules for users; the only place other modules may call.

Phase: 2
"""

from app.modules.users.repository import UsersRepository


class UsersService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: UsersRepository) -> None:
        self.repo = repo
