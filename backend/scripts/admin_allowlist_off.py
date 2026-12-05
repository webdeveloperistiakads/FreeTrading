"""Turns the office allow-list off, for somebody with access to the server. The entries stay.

    python -m scripts.admin_allowlist_off

docs/admin-access.md.

Phase: admin 3
"""

import argparse
import asyncio

from app.core import database
from app.modules.admin.staff_dependencies import build_access_service


async def run() -> bool:
    async with database.SessionLocal() as session:
        was_on = await build_access_service(session).turn_off_from_console()
        await session.commit()
    return was_on


def main() -> None:
    argparse.ArgumentParser(description="Turn the admin allow-list off.").parse_args()
    if asyncio.run(run()):
        print("The allow-list is now off. The admin opens from any internet address again.")
    else:
        print("The allow-list was already off. Nothing changed.")


if __name__ == "__main__":
    main()
