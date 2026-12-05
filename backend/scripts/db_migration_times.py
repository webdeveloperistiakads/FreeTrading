"""Time every migration, forward and backward, on a throwaway database that may be destroyed.

    createdb -T freya_scale freya_scale_mig        # a copy: going back drops tables
    uv run python -m scripts.with_database freya_scale_mig -- \
        uv run python -m scripts.db_migration_times

From the newest revision down: go back one, apply it again (timed, with the data of every older
table still there: this shows what will be slow on real data), then go back and continue. At the
end everything is applied from nothing and the models are compared with the database.
It stops at the first migration that fails.

Some migrations refuse to go back while rows use what they added (0014: online payments). That is
on purpose; on the copy, those rows are rewritten first (BEFORE_GOING_BACK).

Going back before the first migration drops the extensions. Where the three roles were set up
(scripts.db_roles), an administrator made them and the owner may not drop them: that step is then
reported and left out.

Phase: D2
"""

import asyncio
import time

import asyncpg
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from app.core.config import get_settings
from scripts.with_database import is_throwaway

# revision -> changes the throwaway copy needs before that migration can be undone
BEFORE_GOING_BACK = {
    "0014": (
        "UPDATE payments SET status = 'collected' "
        "WHERE status NOT IN ('pending', 'collected', 'failed', 'refunded')",
        "UPDATE orders SET payment_method = 'cod' WHERE payment_method <> 'cod'",
    ),
}


async def rewrite(url: str, statements: tuple[str, ...]) -> None:
    conn = await asyncpg.connect(url)
    try:
        for statement in statements:
            print(f"NOTE on the copy: {statement} -> {await conn.execute(statement, timeout=600)}")
    finally:
        await conn.close()


def timed(action: str, config: Config, revision: str) -> float:
    began = time.perf_counter()
    getattr(command, action)(config, revision)
    return time.perf_counter() - began


def main() -> None:
    settings = get_settings()
    url = make_url(settings.DATABASE_MIGRATE_URL or settings.DATABASE_URL)
    name = url.database or ""
    if settings.ENV != "development" or not is_throwaway(name):
        raise SystemExit(f"Refusing: this destroys data, and {name} is not a throwaway database.")
    config = Config("alembic.ini")
    revisions = list(ScriptDirectory.from_config(config).walk_revisions())  # newest first
    command.upgrade(config, "head")
    rows: list[tuple[str, str, float, float]] = []
    for script in revisions:
        previous = str(script.down_revision or "base")
        if script.revision in BEFORE_GOING_BACK:
            plain = url.set(drivername="postgresql").render_as_string(hide_password=False)
            asyncio.run(rewrite(plain, BEFORE_GOING_BACK[script.revision]))
        try:
            back = timed("downgrade", config, previous)
        except ProgrammingError as exc:
            if previous != "base" or "must be owner of extension" not in str(exc):
                raise
            print(
                f"RESULT {script.revision} not undone: only an administrator may drop its extensions"
            )
            continue
        again = timed("upgrade", config, script.revision)
        timed("downgrade", config, previous)
        title = (script.doc or "").split("\n")[0]
        rows.append((script.revision, title, again, back))
        print(f"RESULT {script.revision} up={again:.2f}s down={back:.2f}s {title}", flush=True)
    print(f"RESULT from nothing to head: {timed('upgrade', config, 'head'):.2f}s")
    command.check(config)
    print(f"RESULT {len(rows)} migrations went back and forward; models match the database")


if __name__ == "__main__":
    main()
