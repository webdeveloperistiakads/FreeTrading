"""Turn a table into a table partitioned by month, and back (docs/db-partitioning.md).

Used by migrations 0020 to 0024.

1. Outside a transaction, while the application keeps working: build `<table>__new` and copy the
   rows in batches, then build its indexes and foreign keys.
2. In one short transaction: lock the table, bring the new one up to date (rows added, changed or
   removed since they were copied), check that both hold the same number of rows, swap the names.

Going forward the old table is kept as `<table>_unpartitioned` until somebody has checked it
(`scripts.db_partitions old`). A run that stops half way is simply started again.
"""

import logging
import time
from dataclasses import dataclass

from alembic import op
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.partitions import (
    KEY,
    MONTHS_AHEAD,
    OLD_SUFFIX,
    TRIGGERS,
    Month,
    create_partition_sql,
    months,
    this_month,
)

BATCH = 20_000
NEW = "__new"
logger = logging.getLogger("alembic.runtime.migration")


@dataclass(frozen=True)
class Index:
    name: str
    definition: str  # "CREATE INDEX name ON public.table USING ..."


def _run(conn: Connection, sql: str) -> int:
    return conn.exec_driver_sql(sql).rowcount


def _plain_indexes(conn: Connection, table: str) -> list[Index]:
    """The indexes that are not behind a constraint (those are made with the constraint)."""
    rows = conn.execute(
        text(
            "SELECT i.relname AS name, pg_get_indexdef(x.indexrelid) AS definition "
            "FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid "
            "WHERE x.indrelid = cast(:table AS regclass) "
            "AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = x.indexrelid) "
            "ORDER BY 1"
        ),
        {"table": table},
    )
    return [Index(r.name, r.definition) for r in rows]


def _foreign_keys(conn: Connection, table: str) -> list[tuple[str, str]]:
    rows = conn.execute(
        text(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = cast(:table AS regclass) AND contype = 'f' ORDER BY 1"
        ),
        {"table": table},
    )
    return [(str(name), str(definition)) for name, definition in rows]


def _constraint_names(conn: Connection, table: str) -> list[str]:
    """Primary key and unique constraints: their indexes' names are unique in the schema."""
    rows = conn.execute(
        text(
            "SELECT conname FROM pg_constraint WHERE conrelid = cast(:table AS regclass) "
            "AND contype IN ('p', 'u')"
        ),
        {"table": table},
    )
    return [str(name) for (name,) in rows]


def _copy_grants(conn: Connection, source: str, target: str) -> None:
    rows = conn.execute(
        text(
            "SELECT quote_ident(r.rolname) AS role, a.privilege_type AS what "
            "FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a "
            "JOIN pg_roles r ON r.oid = a.grantee "
            "WHERE c.oid = cast(:source AS regclass) AND a.grantee <> c.relowner"
        ),
        {"source": source},
    ).all()
    for row in rows:
        _run(conn, f"GRANT {row.what} ON TABLE {target} TO {row.role}")


def _copy(conn: Connection, source: str, target: str) -> int:
    """Every row, BATCH at a time in the order of id, each batch committed on its own."""
    statement = text(
        f"WITH batch AS (SELECT * FROM {source} WHERE id > cast(:after AS uuid) "  # noqa: S608
        f"ORDER BY id LIMIT {BATCH}), put AS (INSERT INTO {target} SELECT * FROM batch) "
        "SELECT id::text, (SELECT count(*) FROM batch) AS n FROM batch ORDER BY id DESC LIMIT 1"
    )
    after, copied = "00000000-0000-0000-0000-000000000000", 0
    while True:
        row = conn.execute(statement, {"after": after}).first()
        if row is None:
            return copied
        after, copied = row[0], copied + row.n


def _catch_up(conn: Connection, source: str, target: str) -> tuple[int, int]:
    """Under the lock: remove what was removed or changed meanwhile, add what is missing."""
    removed = _run(
        conn,
        f"DELETE FROM {target} n WHERE NOT EXISTS "  # noqa: S608
        f"(SELECT 1 FROM {source} o WHERE o.id = n.id)",
    )
    removed += _run(
        conn,
        f"DELETE FROM {target} n USING {source} o "  # noqa: S608
        "WHERE n.id = o.id AND ROW(n.*) IS DISTINCT FROM ROW(o.*)",
    )
    added = _run(
        conn,
        f"INSERT INTO {target} SELECT o.* FROM {source} o WHERE NOT EXISTS "  # noqa: S608
        f"(SELECT 1 FROM {target} n WHERE n.id = o.id)",
    )
    before = conn.exec_driver_sql(f"SELECT count(*) FROM {source}").scalar_one()  # noqa: S608
    after = conn.exec_driver_sql(f"SELECT count(*) FROM {target}").scalar_one()  # noqa: S608
    if before != after:
        raise RuntimeError(f"{source}: {before} rows, but {after} in the copy. Nothing swapped.")
    return added, removed


def _on_new(index: Index, table: str) -> str:
    """The definition of an index of `table`, for the new table, under a temporary name."""
    definition = index.definition.replace(f"INDEX {index.name} ON", f"INDEX {index.name}{NEW} ON")
    for old in (f" ON public.{table} USING ", f" ON ONLY public.{table} USING "):
        definition = definition.replace(old, f" ON public.{table}{NEW} USING ")
    if f"{table}{NEW} USING" not in definition or f"{index.name}{NEW}" not in definition:
        raise RuntimeError(f"cannot rewrite index {index.name}: {index.definition}")
    return definition


def _swap(conn: Connection, table: str) -> float:
    """Lock, catch up. The caller renames. Returns the moment the lock was held from."""
    _run(conn, "SET LOCAL lock_timeout = '5s'")
    _run(conn, f"LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE")
    began = time.perf_counter()
    added, removed = _catch_up(conn, table, table + NEW)
    logger.info("%s: caught up under the lock, +%s -%s rows", table, added, removed)
    return began


def partition(table: str, *, unique_becomes_index: dict[str, str] | None = None) -> None:
    """`unique_becomes_index`: unique constraint of the old table -> the plain index it becomes."""
    new = table + NEW
    began = time.perf_counter()
    with op.get_context().autocommit_block():
        conn = op.get_bind()
        _run(conn, f"DROP TABLE IF EXISTS {new}")  # left by a run that stopped
        _run(
            conn,
            f"CREATE TABLE {new} (LIKE {table} INCLUDING DEFAULTS INCLUDING CONSTRAINTS "
            f"INCLUDING STORAGE INCLUDING COMMENTS) PARTITION BY RANGE ({KEY})",
        )
        _run(conn, f"DROP TABLE IF EXISTS {table}_default")
        _run(conn, f"CREATE TABLE {table}_default PARTITION OF {new} DEFAULT")
        oldest = conn.exec_driver_sql(f"SELECT min({KEY}) FROM {table}").scalar_one()  # noqa: S608
        first = Month.of(oldest) if oldest else this_month()
        wanted = months(min(first, this_month()), this_month().plus(MONTHS_AHEAD))
        for month in wanted:
            _run(conn, create_partition_sql(table, month, new))
        copied = _copy(conn, table, new)
        logger.info("%s: %s rows copied into %s months", table, copied, len(wanted))
        _run(conn, f"ALTER TABLE {new} ADD CONSTRAINT pk_{table}{NEW} PRIMARY KEY (id, {KEY})")
        for index in _plain_indexes(conn, table):
            _run(conn, _on_new(index, table))
        for name, columns in (unique_becomes_index or {}).items():
            _run(conn, f"CREATE INDEX {name}{NEW} ON {new} {columns}")
        for name, definition in _foreign_keys(conn, table):
            _run(conn, f"ALTER TABLE {new} ADD CONSTRAINT {name} {definition}")
        _copy_grants(conn, table, new)
        _run(conn, f"ANALYZE {new}")
    logger.info("%s: built in %.1f s, the table stayed in use", table, time.perf_counter() - began)

    conn = op.get_bind()
    locked = _swap(conn, table)
    plain = [i.name for i in _plain_indexes(conn, table)]
    for name in _constraint_names(conn, table):
        _run(conn, f"ALTER TABLE {table} RENAME CONSTRAINT {name} TO {name}_old")
    for name in plain:
        _run(conn, f"ALTER INDEX {name} RENAME TO {name}_old")
    _run(conn, f"ALTER TABLE {table} RENAME TO {table}{OLD_SUFFIX}")
    _run(conn, f"ALTER TABLE {new} RENAME TO {table}")
    _run(conn, f"ALTER TABLE {table} RENAME CONSTRAINT pk_{table}{NEW} TO pk_{table}")
    for name in (*plain, *(unique_becomes_index or {})):
        _run(conn, f"ALTER INDEX {name}{NEW} RENAME TO {name}")
    for statement in TRIGGERS.get(table, ()):
        _run(conn, statement)
    logger.info("%s: swapped, locked %.1f s", table, time.perf_counter() - locked)


def unpartition(table: str, *, index_becomes_unique: dict[str, str] | None = None) -> None:
    """Back to one plain table holding everything the partitioned one holds now. Months that were
    archived are not brought back. `index_becomes_unique`: plain index -> unique constraint."""
    new = table + NEW
    uniques = index_becomes_unique or {}
    with op.get_context().autocommit_block():
        conn = op.get_bind()
        _run(conn, f"DROP TABLE IF EXISTS {new}")
        _run(
            conn,
            f"CREATE TABLE {new} (LIKE {table} INCLUDING DEFAULTS INCLUDING CONSTRAINTS "
            "INCLUDING STORAGE INCLUDING COMMENTS)",
        )
        copied = _copy(conn, table, new)
        logger.info("%s: %s rows copied back", table, copied)
        _run(conn, f"ALTER TABLE {new} ADD CONSTRAINT pk_{table}{NEW} PRIMARY KEY (id)")
        indexes = _plain_indexes(conn, table)
        for index in indexes:
            if index.name not in uniques:
                _run(conn, _on_new(index, table))
        for index_name, constraint in uniques.items():
            definition = next(i.definition for i in indexes if i.name == index_name)
            columns = definition[definition.index("(") :]
            _run(conn, f"ALTER TABLE {new} ADD CONSTRAINT {constraint}{NEW} UNIQUE {columns}")
        for name, definition in _foreign_keys(conn, table):
            _run(conn, f"ALTER TABLE {new} ADD CONSTRAINT {name} {definition}")
        _copy_grants(conn, table, new)
        _run(conn, f"ANALYZE {new}")

    conn = op.get_bind()
    _swap(conn, table)
    kept = [i.name for i in _plain_indexes(conn, table) if i.name not in uniques]
    _run(conn, f"DROP TABLE {table}")  # its partitions, indexes and triggers go along
    _run(conn, f"DROP TABLE IF EXISTS {table}{OLD_SUFFIX}")  # older than the data just copied
    _run(conn, f"ALTER TABLE {new} RENAME TO {table}")
    for name in (f"pk_{table}", *uniques.values()):
        _run(conn, f"ALTER TABLE {table} RENAME CONSTRAINT {name}{NEW} TO {name}")
    for name in kept:
        _run(conn, f"ALTER INDEX {name}{NEW} RENAME TO {name}")
