"""Run a command against another database of the same local server, for big or risky tests.

    uv run python -m scripts.with_database freya_scale -- uv run alembic upgrade head

DATABASE_URL, DATABASE_MIGRATE_URL and DATABASE_READ_URL keep their user, password and server from
backend/.env; only the database name changes. Nothing is printed. The name must contain "scale" or
"load", so the development database can never be the target.

Phase: D2
"""

import os
import subprocess  # nosec B404
import sys

from sqlalchemy.engine import make_url

from scripts.env_file import read_values

KEYS = ("DATABASE_URL", "DATABASE_MIGRATE_URL", "DATABASE_READ_URL")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")


def is_throwaway(name: str) -> bool:
    return "scale" in name or "load" in name


def urls_for(database: str) -> dict[str, str]:
    if not is_throwaway(database):
        raise SystemExit(f"Refusing: '{database}' has neither 'scale' nor 'load' in its name.")
    values = read_values()
    found: dict[str, str] = {}
    for key in KEYS:
        url = make_url(values[key])
        if url.host not in LOCAL_HOSTS:
            raise SystemExit(f"Refusing: {key} is not on this computer.")
        found[key] = url.set(database=database).render_as_string(hide_password=False)
    return found


def main() -> None:
    if len(sys.argv) < 4 or sys.argv[2] != "--":
        raise SystemExit("Use: python -m scripts.with_database <database> -- <command ...>")
    environment = {**os.environ, **urls_for(sys.argv[1])}
    raise SystemExit(subprocess.call(sys.argv[3:], env=environment))  # noqa: S603  # nosec B603


if __name__ == "__main__":
    main()
