"""The schema keeps the rules of scripts/db_audit.py: a new table without a primary key, with a
foreign key that has no index, or with money that is not BIGINT poisha makes this fail.

The first test audits the tables the models make (the migration check keeps them equal to the
migrated database). The second proves the audit notices each broken rule.

Phase: D1
"""

import asyncpg
import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.database import Base
from conftest import _test_url
from scripts.db_audit import findings, report, table_sizes


async def connect() -> asyncpg.Connection:
    url = make_url(_test_url()).set(drivername="postgresql")
    return await asyncpg.connect(url.render_as_string(hide_password=False))


async def test_the_schema_keeps_the_rules(db_engine: AsyncEngine) -> None:
    conn = await connect()
    try:
        found = await findings(conn)
    finally:
        await conn.close()
    # the application's own tables: other tests declare probe tables on the same Base
    probes = {
        mapper.local_table.name  # type: ignore[attr-defined]
        for mapper in Base.registry.mappers
        if not mapper.class_.__module__.startswith("app.")
    }
    ours = set(Base.metadata.tables) - probes - {"idem_probe"}
    assert len(ours) > 50
    broken = [
        f"{f.rule}: {f.where} ({f.detail})"
        for f in found
        if f.level == "error" and f.where.split(".")[0] in ours
    ]
    assert not broken, "fix these, or accept one in scripts/db_audit.py with its reason:\n" + (
        "\n".join(broken)
    )


BAD = """
CREATE SCHEMA audit_probe;
CREATE TABLE audit_probe.parents (id uuid PRIMARY KEY,
    created_at timestamptz, updated_at timestamptz);
CREATE TABLE audit_probe.no_key (created_at timestamptz, updated_at timestamptz);
CREATE TABLE audit_probe.bad (
    id serial PRIMARY KEY,
    parent_id uuid REFERENCES audit_probe.parents (id),
    other_id uuid REFERENCES audit_probe.parents (id),
    price integer,
    fee_poisha integer,
    total numeric(10,2),
    weight real,
    status text,
    a int,
    b int
);
CREATE INDEX bad_a ON audit_probe.bad (a);
CREATE INDEX bad_a_again ON audit_probe.bad (a);
CREATE INDEX bad_b ON audit_probe.bad (b);
CREATE INDEX bad_b_a ON audit_probe.bad (b, a);
-- a partial index does not cover a foreign key
CREATE INDEX bad_other ON audit_probe.bad (other_id) WHERE a > 0;
CREATE TABLE audit_probe.addresses (id uuid PRIMARY KEY,
    created_at timestamptz, updated_at timestamptz);
"""


async def test_the_audit_notices_each_broken_rule(db_engine: AsyncEngine) -> None:
    conn = await connect()
    transaction = conn.transaction()
    await transaction.start()
    try:
        await conn.execute(BAD)
        found = await findings(conn, "audit_probe")
        sizes = await table_sizes(conn, "audit_probe")
    finally:
        await transaction.rollback()
        await conn.close()
    seen = {(f.rule, f.where) for f in found if f.level != "accepted"}
    wanted = {
        ("no primary key", "no_key"),
        ("primary key not UUID", "bad"),
        ("foreign key without index", "bad.parent_id"),
        ("foreign key without index", "bad.other_id"),
        ("no created_at", "bad"),
        ("no updated_at", "bad"),
        ("money column not named _poisha", "bad.price"),
        ("money not BIGINT", "bad.fee_poisha"),
        ("approximate number type", "bad.total"),
        ("approximate number type", "bad.weight"),
        ("status without CHECK", "bad.status"),
        ("duplicate index", "bad.bad_a_again"),
        ("redundant index", "bad.bad_b"),
        ("index never used", "bad.bad_b_a"),
        ("no soft delete", "addresses"),
    }
    assert wanted <= seen, sorted(wanted - seen)
    text = report(found, sizes, "probe")
    assert "## Rules broken" in text and "`bad.parent_id`" in text and "| `no_key` | 0 |" in text
    assert "indexes were never used" in text


@pytest.mark.parametrize("name", ["amount_poisha", "commission_bps", "paid_at", "refund_method"])
def test_names_that_are_not_money_are_left_alone(name: str) -> None:
    from scripts.db_audit import check_money

    kind = "bigint" if name.endswith("_poisha") else "integer"
    assert check_money({"t": [{"table": "t", "column": name, "type": kind}]}) == []
