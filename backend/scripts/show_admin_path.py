"""The private address of the admin, for somebody with access to the server.

    python -m scripts.show_admin_path            # show the link
    python -m scripts.show_admin_path --reset    # make a new one; the old one stops working

Resetting also gives the staff API a new name, so everybody signs in again at the new link. The
website notices within 30 seconds. docs/admin-access.md.

Phase: admin 3
"""

import argparse
import asyncio

from app.core import database
from app.modules.admin.staff_dependencies import build_access_service


async def run(reset: bool) -> list[str]:
    async with database.SessionLocal() as session:
        access = build_access_service(session)
        if reset:
            link = await access.reset_from_console()
            lines = ["A new private link was made. The old one no longer works.", link]
        else:
            row = await access.row()
            lines = ["The private admin link:", access.link(row)]
            if not access.open_for_business(row):
                lines.append("It is guessable, so the admin is SHUT. Run this again with --reset.")
        await session.commit()
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Show or reset the private admin link.")
    parser.add_argument("--reset", action="store_true", help="make a new random link")
    print("\n".join(asyncio.run(run(parser.parse_args().reset))))


if __name__ == "__main__":
    main()
