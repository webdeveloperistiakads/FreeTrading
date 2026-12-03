"""Create a staff account (admin, operations, finance, support or pharmacist), or give an existing
account that role. The first admin made while there is no owner becomes the owner.

    uv run python -m scripts.create_admin --phone 01712345678 --name "Your Name" [--email you@x.com]
    uv run python -m scripts.create_admin --phone 01712345678 --role support
    uv run python -m scripts.create_admin --phone 01712345678 --role pharmacist --name "Apa"

A new account asks for its password twice (nothing is shown as you type), or reads it from the
ADMIN_PASSWORD environment variable: 12 characters or more and not a common one. An existing
account keeps its password. Staff set up two-factor at their first sign in. In the admin panel the
owner invites staff instead and never sees a password.

Run it only on your own machine or on the server by the owner: whoever can run it is an admin.

Phase: 6
"""

import argparse
import asyncio
import getpass
import os

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.password_rules import password_problem
from app.core.permissions import Role
from app.core.phone import normalize_phone
from app.modules.admin.dependencies import build_admin_service, build_staff_service
from app.modules.locations.repository import LocationsRepository
from app.modules.locations.service import LocationsService
from app.modules.users.repository import UsersRepository
from app.modules.users.service import UsersService
from app.workers.db import task_session

STAFF_ROLES = ("admin", "operations", "finance", "support", "pharmacist")


def ask_password() -> str:
    given = os.environ.get("ADMIN_PASSWORD")
    if given:
        return given
    first = getpass.getpass("Password (12 characters or more): ")
    if first != getpass.getpass("Again: "):
        raise SystemExit("The two passwords are not the same.")
    return first


def _users(session: AsyncSession) -> UsersService:
    return UsersService(UsersRepository(session), LocationsService(LocationsRepository(session)))


async def run(phone: str, role: str, name: str | None, email: str | None) -> str:
    number = normalize_phone(phone)
    if number is None:
        raise SystemExit("Enter a Bangladesh mobile number, for example 01712345678.")
    if role not in STAFF_ROLES:
        raise SystemExit("The role must be one of: " + ", ".join(STAFF_ROLES) + ".")
    async with task_session() as session:
        users = _users(session)
        user = await users.get_by_phone(number)
        created = user is None
        if user is None:
            if not name:
                raise SystemExit("There is no account with this number: give --name to make one.")
            password = ask_password()
            problem = password_problem(password, name=name, email=email)
            if problem:
                raise SystemExit(problem)
            user = await users.create_user(
                name=name,
                phone=number,
                email=email,
                password=password,
                phone_verified=True,
                roles=[Role(role)],
            )
        else:
            await users.add_role(user.id, Role(role))
        await build_admin_service(session).record_audit(
            action="staff.create" if created else "staff.add_role",
            entity_type="user",
            entity_id=str(user.id),
            actor_role="script",
            after={"role": role},
        )
        held = await users.get_by_phone(number)
        assert held is not None  # noqa: S101  (made or found above)
        owner = await build_staff_service(session).register(held.id, held.role_names)
    done = f"{'Created a new account with' if created else 'Added'} the {role} role."
    return done + (" This account is the owner." if owner else "")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a staff account.")
    parser.add_argument("--phone", required=True)
    parser.add_argument("--name")
    parser.add_argument("--email")
    parser.add_argument("--role", choices=STAFF_ROLES, default="admin")
    args = parser.parse_args()
    print(asyncio.run(run(args.phone, args.role, args.name, args.email)))


if __name__ == "__main__":
    main()
