"""FastAPI dependencies specific to users.

Phase: 2
"""

from app.api.deps import DbSession
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService


def get_users_service(session: DbSession) -> UsersService:
    return UsersService(UsersRepository(session))
