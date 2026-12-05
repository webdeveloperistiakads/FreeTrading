"""Check the live database schema against the project's rules. Reads only.

    uv run python -m scripts.db_audit                        # prints the report
    uv run python -m scripts.db_audit --write                # and saves docs/db-audit.md
    uv run python -m scripts.db_audit --url postgresql://... # another database

It connects with DATABASE_READ_URL, else DATABASE_URL, in a read-only transaction.

A table split into partitions (docs/db-partitioning.md) is checked once, as one table: its
partitions are copies of it. Its primary key may also hold the column it is split by. The old copy
a partitioning migration keeps ("..._unpartitioned") is only reported as waiting to be dropped.

A finding is an "error" (a rule is broken: tests/test_db_audit.py fails), a "warning" (worth a
look) or "accepted" (a deliberate exception, listed below with its reason). To accept a new one,
add it to ACCEPTED with the reason; do not weaken a rule.

Phase: D1
"""

import argparse
import asyncio
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import asyncpg

from app.core.config import get_settings
from app.core.partitions import OLD_SUFFIX

REPORT = Path(__file__).resolve().parents[2] / "docs" / "db-audit.md"
SKIP_TABLES = {"alembic_version"}

# (rule, table or table.column) -> why this is right
ACCEPTED: dict[tuple[str, str], str] = {
    ("primary key not UUID", "user_roles"): (
        "a link table: (user_id, role) is its natural key and the rule it must hold"
    ),
    ("approximate number type", "products.rating_avg"): (
        "an average of stars shown to 2 decimals, not money; NUMERIC is exact"
    ),
    ("approximate number type", "sellers.rating_avg"): (
        "an average of stars shown to 2 decimals, not money; NUMERIC is exact"
    ),
    ("no soft delete", "product_images"): (
        "the shop removes a picture and its files; order lines keep their own copy of the address"
    ),
    ("no soft delete", "product_questions"): "the application never deletes a question",
}
# Tables whose rows are written once and never changed: no updated_at on purpose.
WRITE_ONCE = {
    "audit_logs": "an audit log is never changed",
    "seller_ledger_entries": "the ledger is append only (a trigger refuses changes)",
    "order_status_events": "history: one row per move",
    "stock_movements": "history: one row per movement",
    "idempotency_keys": "short lived, written once and its answer filled in the same transaction",
}
# Tables that people remove rows from while history still points at them.
SOFT_DELETE_EXPECTED = (
    "users",
    "addresses",
    "products",
    "product_variants",
    "brands",
    "categories",
    "banners",
    "home_sections",
    "reviews",
    "seller_payout_accounts",
    "sellers",
    "coupons",
    "seller_plans",
    "product_images",
    "product_questions",
)
# Columns that switch a row off instead: as good as a soft delete.
SWITCHES = ("is_active", "active", "status", "revoked_at", "removed_at", "hidden_at")
MONEY_WORDS = re.compile(
    r"(amount|price|fee|total|discount|commission|balance|cost|charge|refund|cash|paid|salary)"
)
NOT_MONEY = re.compile(
    r"(_bps$|_pct$|_percent$|_count$|_qty$|_id$|_at$|_by$|_status$|_method$|_note$|_ref$|"
    r"_reference$|^is_|_kind$|_type$|_reason$|_days$|_limit$|_name$|_key$)"
)
APPROXIMATE_TYPES = ("real", "double precision", "numeric", "money")


@dataclass(frozen=True)
class Finding:
    rule: str
    where: str
    detail: str
    level: str = "error"  # error, warning, accepted


async def _rows(conn: asyncpg.Connection, sql: str, *args: Any) -> list[dict[str, Any]]:
    return [dict(r) for r in await conn.fetch(sql, *args)]


async def columns(conn: asyncpg.Connection, schema: str) -> list[dict[str, Any]]:
    return await _rows(
        conn,
        """SELECT c.relname AS table, a.attname AS column,
                  format_type(a.atttypid, a.atttypmod) AS type, t.typtype AS typtype
           FROM pg_attribute a
           JOIN pg_class c ON c.oid = a.attrelid AND c.relkind IN ('r', 'p')
               AND NOT c.relispartition
           JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = $1
           JOIN pg_type t ON t.oid = a.atttypid
           WHERE a.attnum > 0 AND NOT a.attisdropped
           ORDER BY 1, a.attnum""",
        schema,
    )


async def indexes(conn: asyncpg.Connection, schema: str) -> list[dict[str, Any]]:
    return await _rows(
        conn,
        """SELECT t.relname AS table, i.relname AS name, x.indisunique AS unique,
                  x.indisprimary AS primary, x.indisvalid AS valid, am.amname AS method,
                  pg_get_expr(x.indpred, x.indrelid) AS predicate,
                  ARRAY(SELECT pg_get_indexdef(x.indexrelid, k, true)
                        FROM generate_series(1, x.indnkeyatts) k ORDER BY k) AS columns,
                  x.indclass::text AS classes, x.indoption::text AS options,
                  -- an index of a partitioned table is used through those of its partitions
                  (SELECT coalesce(sum(u.idx_scan), 0)::bigint
                   FROM (SELECT i.oid AS id UNION SELECT relid FROM pg_partition_tree(i.oid)) p
                   JOIN pg_stat_all_indexes u ON u.indexrelid = p.id) AS scans,
                  pg_relation_size(i.oid) AS bytes,
                  EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = i.oid) AS constraint
           FROM pg_index x
           JOIN pg_class i ON i.oid = x.indexrelid
           JOIN pg_class t ON t.oid = x.indrelid
           JOIN pg_am am ON am.oid = i.relam
           JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = $1
           WHERE NOT t.relispartition
           ORDER BY 1, 2""",
        schema,
    )


def _by_table(found: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    tables: dict[str, list[dict[str, Any]]] = {}
    for row in found:
        name = row["table"]
        if name not in SKIP_TABLES and not name.endswith(OLD_SUFFIX):
            tables.setdefault(row["table"], []).append(row)
    return tables


async def partition_keys(conn: asyncpg.Connection, schema: str) -> dict[str, set[str]]:
    """Partitioned table -> the columns it is split by."""
    rows = await _rows(
        conn,
        """SELECT t.relname AS table, a.attname AS column
           FROM pg_partitioned_table p
           JOIN pg_class t ON t.oid = p.partrelid
           JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = $1
           JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY (p.partattrs)""",
        schema,
    )
    keys: dict[str, set[str]] = {}
    for row in rows:
        keys.setdefault(row["table"], set()).add(row["column"])
    return keys


def check_primary_keys(
    cols: dict[str, list[dict[str, Any]]],
    idx: dict[str, list[dict[str, Any]]],
    split_by: dict[str, set[str]] | None = None,
) -> list[Finding]:
    found = []
    for table, table_columns in cols.items():
        primary = next((i for i in idx.get(table, []) if i["primary"]), None)
        if primary is None:
            found.append(Finding("no primary key", table, "every table needs one"))
            continue
        types = {c["column"]: c["type"] for c in table_columns}
        # PostgreSQL wants the partition column in the key; the rest must still be the UUID
        own = [c for c in primary["columns"] if c not in (split_by or {}).get(table, set())]
        wrong = [f"{name} {types.get(name)}" for name in own if types.get(name) != "uuid"]
        if wrong or not own:
            found.append(Finding("primary key not UUID", table, ", ".join(wrong)))
    return found


async def check_foreign_keys(
    conn: asyncpg.Connection, schema: str, idx: dict[str, list[dict[str, Any]]]
) -> list[Finding]:
    keys = await _rows(
        conn,
        """SELECT t.relname AS table, k.conname AS name, r.relname AS target,
                  ARRAY(SELECT a.attname FROM unnest(k.conkey) WITH ORDINALITY u(num, ord)
                        JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = u.num
                        ORDER BY u.ord) AS columns
           FROM pg_constraint k
           JOIN pg_class t ON t.oid = k.conrelid
           JOIN pg_class r ON r.oid = k.confrelid
           JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = $1
           WHERE k.contype = 'f' AND k.conparentid = 0 AND NOT t.relispartition
           ORDER BY 1, 2""",
        schema,
    )
    found = []
    for key in keys:
        if key["table"].endswith(OLD_SUFFIX):
            continue
        wanted = list(key["columns"])
        covered = any(
            i["valid"]
            and i["method"] == "btree"
            # a partial index does not serve a delete or a join of every row
            and i["predicate"] in (None, *(f"({c} IS NOT NULL)" for c in wanted))
            and set(i["columns"][: len(wanted)]) == set(wanted)
            for i in idx.get(key["table"], [])
        )
        if not covered:
            found.append(
                Finding(
                    "foreign key without index",
                    f"{key['table']}.{','.join(wanted)}",
                    f"points at {key['target']}",
                )
            )
    return found


def check_timestamps(cols: dict[str, list[dict[str, Any]]]) -> list[Finding]:
    found = []
    for table, table_columns in cols.items():
        names = {c["column"] for c in table_columns}
        for wanted in ("created_at", "updated_at"):
            if wanted in names:
                continue
            level = "accepted" if wanted == "updated_at" and table in WRITE_ONCE else "error"
            detail = WRITE_ONCE[table] if level == "accepted" else f"no {wanted}"
            found.append(Finding(f"no {wanted}", table, detail, level))
    return found


def check_money(cols: dict[str, list[dict[str, Any]]]) -> list[Finding]:
    found = []
    for table, table_columns in cols.items():
        for c in table_columns:
            name, kind, where = c["column"], c["type"], f"{table}.{c['column']}"
            if kind.startswith(APPROXIMATE_TYPES):
                found.append(Finding("approximate number type", where, kind))
                continue
            if name.endswith("_poisha"):
                if kind != "bigint":
                    found.append(Finding("money not BIGINT", where, kind))
            elif (
                kind in ("integer", "bigint", "smallint")
                and MONEY_WORDS.search(name)
                and not NOT_MONEY.search(name)
            ):
                found.append(Finding("money column not named _poisha", where, kind))
    return found


async def check_statuses(
    conn: asyncpg.Connection, schema: str, cols: dict[str, list[dict[str, Any]]]
) -> list[Finding]:
    checked: set[str] = set()
    for row in await _rows(
        conn,
        """SELECT t.relname AS table, a.attname AS column
           FROM pg_constraint k
           JOIN pg_class t ON t.oid = k.conrelid
           JOIN pg_namespace n ON n.oid = t.relnamespace AND n.nspname = $1
           JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = ANY (k.conkey)
           WHERE k.contype = 'c'""",
        schema,
    ):
        checked.add(f"{row['table']}.{row['column']}")
    found = []
    for table, table_columns in cols.items():
        for c in table_columns:
            name = c["column"]
            is_status = name == "status" or name.endswith("_status")
            textual = c["type"].startswith(("character", "text", "citext"))
            if is_status and textual and c["typtype"] != "e" and f"{table}.{name}" not in checked:
                found.append(Finding("status without CHECK", f"{table}.{name}", c["type"]))
    return found


def check_indexes(idx: dict[str, list[dict[str, Any]]]) -> list[Finding]:
    found = []
    for table, items in idx.items():
        for a in items:
            if a["primary"] or a["constraint"] or a["unique"]:
                continue
            for b in items:
                if a is b or a["method"] != b["method"] or a["predicate"] != b["predicate"]:
                    continue
                size = len(a["columns"])
                same_start = (
                    b["columns"][:size] == a["columns"]
                    and b["classes"].split()[:size] == a["classes"].split()
                    and b["options"].split()[:size] == a["options"].split()
                )
                if not same_start:
                    continue
                if len(b["columns"]) == size:
                    # two equal indexes: report the later name once
                    if a["name"] > b["name"] or b["unique"]:
                        found.append(
                            Finding(
                                "duplicate index", f"{table}.{a['name']}", f"same as {b['name']}"
                            )
                        )
                        break
                else:
                    found.append(
                        Finding(
                            "redundant index",
                            f"{table}.{a['name']}",
                            f"({', '.join(a['columns'])}) is the start of {b['name']}",
                        )
                    )
                    break
        for a in items:
            if not a["valid"]:
                found.append(Finding("invalid index", f"{table}.{a['name']}", "rebuild it"))
            elif a["scans"] == 0 and not a["unique"] and not a["primary"]:
                found.append(
                    Finding(
                        "index never used",
                        f"{table}.{a['name']}",
                        "no scan since the statistics began (only a hint on a quiet database)",
                        "warning",
                    )
                )
    return found


def check_soft_delete(cols: dict[str, list[dict[str, Any]]]) -> list[Finding]:
    found = []
    for table in SOFT_DELETE_EXPECTED:
        if table not in cols:
            continue
        names = {c["column"] for c in cols[table]}
        if "deleted_at" in names:
            continue
        switch = next((s for s in SWITCHES if s in names), None)
        if switch:
            found.append(
                Finding("no soft delete", table, f"switched off with {switch} instead", "accepted")
            )
        else:
            found.append(Finding("no soft delete", table, "rows can only be erased", "warning"))
    return found


async def findings(conn: asyncpg.Connection, schema: str = "public") -> list[Finding]:
    cols = _by_table(await columns(conn, schema))
    idx = _by_table(await indexes(conn, schema))
    found = [
        *check_primary_keys(cols, idx, await partition_keys(conn, schema)),
        *await check_foreign_keys(conn, schema, idx),
        *check_timestamps(cols),
        *check_money(cols),
        *await check_statuses(conn, schema, cols),
        *check_indexes(idx),
        *check_soft_delete(cols),
    ]
    kept = await _rows(
        conn,
        """SELECT c.relname AS table FROM pg_class c
           JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = $1
           WHERE c.relkind = 'r' AND right(c.relname, length($2)) = $2 ORDER BY 1""",
        schema,
        OLD_SUFFIX,
    )
    found += [
        Finding(
            "old copy kept",
            row["table"],
            "check it, then drop it: scripts.db_partitions old --drop",
            "warning",
        )
        for row in kept
    ]
    result = []
    for f in found:
        reason = ACCEPTED.get((f.rule, f.where))
        result.append(Finding(f.rule, f.where, reason, "accepted") if reason else f)
    return result


async def table_sizes(conn: asyncpg.Connection, schema: str = "public") -> list[dict[str, Any]]:
    tables = await _rows(
        conn,
        """SELECT c.relname AS table, sum(pg_total_relation_size(p.id))::bigint AS total,
                  sum(pg_relation_size(p.id))::bigint AS heap,
                  sum(pg_indexes_size(p.id))::bigint AS indexes
           FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = $1
           -- a partitioned table is the sum of its partitions
           CROSS JOIN LATERAL (
               SELECT c.oid AS id UNION SELECT relid FROM pg_partition_tree(c.oid)
           ) p
           WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
           GROUP BY c.relname ORDER BY total DESC, 1""",
        schema,
    )
    for t in tables:
        name = t["table"].replace('"', '""')
        t["rows"] = await conn.fetchval(f'SELECT count(*) FROM "{schema}"."{name}"')  # noqa: S608
    return tables


def _size(bytes_: int) -> str:
    for unit in ("B", "kB", "MB"):
        if bytes_ < 1024:
            return f"{bytes_:.0f} {unit}"
        bytes_ /= 1024  # type: ignore[assignment]
    return f"{bytes_:.1f} GB"


def report(found: list[Finding], sizes: list[dict[str, Any]], database: str) -> str:
    lines = [
        "# Database audit",
        "",
        f"Made by `scripts/db_audit.py` on {date.today():%Y-%m-%d}, database `{database}` "
        f"({len(sizes)} tables). Reads only.",
        "",
    ]
    lines += [
        "The first run (2026-11-29, schema 0015) found 24 broken rules that migration 0016 fixed: "
        "19 indexes that repeated the start of another index, 3 status columns without a CHECK "
        "(`order_status_events.from_status`, `to_status`, `shipment_events.status`) and "
        "`user_roles` without `created_at` and `updated_at` (older rows carry the time of that "
        "migration). The 3 others are accepted below.",
        "",
    ]
    for level, title in (
        ("error", "Rules broken"),
        ("warning", "Warnings"),
        ("accepted", "Deliberate exceptions"),
    ):
        some = [f for f in found if f.level == level]
        lines += [f"## {title} ({len(some)})", ""]
        if not some:
            lines += ["None.", ""]
            continue
        unused = [f for f in some if f.rule == "index never used"]
        if unused:
            some = [f for f in some if f.rule != "index never used"]
            names = ", ".join(f"`{f.where}`" for f in unused)
            lines += [
                f"**{len(unused)} indexes were never used** since the statistics began. On a quiet "
                "or new database this says nothing: look again after weeks of real traffic, and "
                f"never drop a unique index or one behind a foreign key for it. {names}",
                "",
            ]
        if not some:
            continue
        lines += ["| Rule | Where | Detail |", "| --- | --- | --- |"]
        lines += [f"| {f.rule} | `{f.where}` | {f.detail} |" for f in some]
        lines.append("")
    lines += [
        "## Tables",
        "",
        "| Table | Rows | Total size | Data | Indexes |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    lines += [
        f"| `{t['table']}` | {t['rows']:,} | {_size(t['total'])} | {_size(t['heap'])} | "
        f"{_size(t['indexes'])} |"
        for t in sizes
    ]
    return "\n".join(lines) + "\n"


async def run(url: str) -> tuple[list[Finding], str]:
    conn = await asyncpg.connect(url.replace("+asyncpg", ""))
    try:
        async with conn.transaction(readonly=True):
            found = await findings(conn)
            sizes = await table_sizes(conn)
            database = await conn.fetchval("SELECT current_database()")
    finally:
        await conn.close()
    return found, report(found, sizes, database)


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit the database schema (reads only).")
    parser.add_argument("--url", default="")
    parser.add_argument("--write", action="store_true", help=f"save {REPORT.name} in docs/")
    parser.add_argument("--output", default="", help="another file to save to")
    args = parser.parse_args()
    settings = get_settings()
    url = args.url or settings.DATABASE_READ_URL or settings.DATABASE_URL
    found, text = asyncio.run(run(url))
    print(text)
    if args.write or args.output:
        Path(args.output or REPORT).write_text(text, encoding="utf-8")
    errors = sum(f.level == "error" for f in found)
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
