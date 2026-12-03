"""Create or reset ONE admin account for a development machine.

    uv run python -m scripts.create_dev_admin

It asks for the phone number and then twice for a password (12 characters or more; nothing is
shown as you type). The password cannot be given on the command line or in an environment
variable, and it is never printed or written to a file: only its hash goes into the database.

While there is no owner, the account becomes the owner.

A new phone number gets a new admin account. The number of an existing admin gets the new
password: the account is made active again and every device signed in to it is signed out. The
number of any other account is refused. It refuses to run unless ENV is development.

Phase: seller center, clean up
"""

import asyncio
import getpass
import sys
import warnings

from app.core.config import get_settings
from app.core.permissions import Role
from app.core.phone import normalize_phone
from app.modules.admin.dependencies import build_admin_service, build_staff_service
from app.modules.auth.dependencies import build_auth_service
from app.modules.users.dependencies import build_users_service
from app.workers.db import task_session

MIN_LENGTH = 12
MAX_LENGTH = 128
NAME = "Development Admin"


class Refusal(SystemExit):
    pass


def ensure_development() -> None:
    if get_settings().ENV != "development":
        raise Refusal("Refusing: this script only runs when ENV is development.")


def ask_phone() -> str:
    number = normalize_phone(input("Phone number of the development admin: "))
    if number is None:
        raise Refusal("Enter a Bangladesh mobile number, for example 01712345678.")
    return number


def _hidden(prompt: str) -> str:
    with warnings.catch_warnings():
        # getpass only warns when it cannot hide the typing: stop instead
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass(prompt)
        except getpass.GetPassWarning:
            raise Refusal("This window cannot hide a password. Use another terminal.") from None


def ask_password() -> str:
    first = _hidden(f"Password ({MIN_LENGTH} characters or more): ")
    if not MIN_LENGTH <= len(first) <= MAX_LENGTH:
        raise Refusal(f"The password needs {MIN_LENGTH} to {MAX_LENGTH} characters.")
    if first != _hidden("Again: "):
        raise Refusal("The two passwords are not the same.")
    return first


async def run() -> str:
    ensure_development()
    phone = ask_phone()
    async with task_session() as session:
        users = build_users_service(session)
        user = await users.get_by_phone(phone)
        if user is not None and Role.ADMIN not in user.role_names:
            raise Refusal(
                "That number belongs to an account that is not an admin. Use another number."
            )
        password = ask_password()
        if user is None:
            user = await users.create_user(
                name=NAME,
                phone=phone,
                password=password,
                phone_verified=True,
                roles=[Role.ADMIN],
            )
            action, done = "staff.create", "Created"
        else:
            # first: it ends the read transaction before it hashes
            await users.set_password(user, password)
            user.status = "active"
            await build_auth_service(session).revoke_other_sessions(user.id, None, "password_reset")
            action, done = "staff.reset", "Reset"
        await build_admin_service(session).record_audit(
            action=action,
            entity_type="user",
            entity_id=str(user.id),
            actor_role="script",
            after={"role": "admin", "status": "active"},
        )
        user_id = user.id
        owner = await build_staff_service(session).register(user_id, [Role.ADMIN.value])
    return f"{done} the development admin {user_id}{' (the owner)' if owner else ''}."


def main() -> None:
    if len(sys.argv) > 1:
        # a password on the command line would stay in the shell history
        raise Refusal("This script takes no arguments: it asks at the prompt.")
    print(asyncio.run(run()))


if __name__ == "__main__":
    main()
