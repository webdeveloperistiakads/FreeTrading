"""FastAPI dependencies of staff sign in and the team. Kept apart from dependencies.py, which the
users module builds on (this file builds on the users and auth modules).

Phase: admin 2
"""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import DbSession
from app.core.rate_limit import client_ip
from app.modules.admin.access_repository import AccessRepository
from app.modules.admin.access_service import AccessService
from app.modules.admin.dependencies import build_admin_service, build_staff_service
from app.modules.admin.staff_auth_service import Client, StaffAuthService
from app.modules.admin.staff_repository import StaffRepository
from app.modules.admin.team_service import TeamService
from app.modules.auth.dependencies import build_auth_service
from app.modules.users.dependencies import build_users_service


def build_staff_auth_service(session: AsyncSession) -> StaffAuthService:
    return StaffAuthService(
        StaffRepository(session),
        build_staff_service(session),
        build_admin_service(session),
        build_users_service(session),
    )


def build_access_service(session: AsyncSession) -> AccessService:
    return AccessService(
        AccessRepository(session),
        build_admin_service(session),
        build_users_service(session),
        build_staff_auth_service(session),
    )


def build_team_service(session: AsyncSession) -> TeamService:
    return TeamService(
        StaffRepository(session),
        build_admin_service(session),
        build_users_service(session),
        build_auth_service(session),
        build_staff_auth_service(session),
        build_access_service(session),
    )


def get_access_service(session: DbSession) -> AccessService:
    return build_access_service(session)


def get_staff_auth_service(session: DbSession) -> StaffAuthService:
    return build_staff_auth_service(session)


def get_team_service(session: DbSession) -> TeamService:
    return build_team_service(session)


def get_client(request: Request) -> Client:
    return Client(client_ip(request), request.headers.get("user-agent"))


StaffSignIn = Annotated[StaffAuthService, Depends(get_staff_auth_service)]
Team = Annotated[TeamService, Depends(get_team_service)]
Caller = Annotated[Client, Depends(get_client)]
AccessControl = Annotated[AccessService, Depends(get_access_service)]
