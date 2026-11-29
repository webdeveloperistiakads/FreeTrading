"""Guards the database keeps by itself, whatever the code does. Each test tries to break one.

The rules of migration 0018 and the older ones: stock, quantities, money, one payout per shop and
run day, one invoice per order, one idempotency key per user, an append only ledger, and no
cascade that removes money or order history.

Phase: D3
"""

import importlib.util
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import CheckConstraint, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import Base
from app.core.limits import MAX_ITEM_QTY
from app.modules.promotions.dependencies import build_promotions_service
from tests.factories.checkout import fill, order
from tests.factories.money import parcel_id
from tests.factories.phase7 import received_parcel
from tests.factories.seller import ShopWorld, booked, make_world

_file = Path(__file__).resolve().parents[1] / "migrations/versions/0018_integrity_guards.py"
_spec = importlib.util.spec_from_file_location("guards", _file)
assert _spec and _spec.loader
guards = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guards)


async def refused(session: AsyncSession, sql: str, **values: Any) -> str:
    """Run it in a savepoint; the database must say no. Returns what it said."""
    point = await session.begin_nested()
    try:
        await session.execute(text(sql), values)
    except (IntegrityError, DBAPIError) as exc:
        await point.rollback()
        return str(exc.orig)
    await point.rollback()
    raise AssertionError(f"the database accepted: {sql} {values}")


# table -> one change that breaks each rule of that table
BREAK: dict[str, dict[str, str]] = {
    "product_variants": {
        "reserved_within_stock": "reserved = stock + 1",
        "stock_not_negative": "stock = -1, reserved = -2",
        "reserved_not_negative": "reserved = -1",
        "price_not_negative": "price_poisha = -1",
        "compare_price_not_negative": "compare_at_price_poisha = -1",
        "weight_not_negative": "weight_grams = -1",
    },
    "products": {"prices_not_negative": "min_price_poisha = -1"},
    "cart_items": {"price_not_negative": "price_at_add_poisha = -1", "qty_range": "qty = 0"},
    "coupons": {"amounts_not_negative": "value = 0"},
    "coupon_redemptions": {"discount_not_negative": "discount_poisha = -1"},
    "flash_sale_items": {
        "sale_price_not_negative": "sale_price_poisha = -1",
        "sold_within_limit": "sold = stock_limit + 1",
        "per_user_limit_positive": "per_user_limit = 0",
    },
    "order_items": {
        "qty_max": f"qty = {MAX_ITEM_QTY + 1}",
        "qty_positive": "qty = 0",
        "amounts_not_negative": "line_total_poisha = -1",
    },
    "orders": {
        "amounts_not_negative": "discount_poisha = -1",
        "total_not_negative": "total_poisha = -1",
    },
    "seller_orders": {
        "amounts_not_negative": "commission_poisha = -1",
        "commission_rate": "commission_bps = 10001",
    },
    "sellers": {"commission_rate": "commission_bps = -1"},
    "shipments": {"cod_not_negative": "cod_amount_poisha = -1"},
    "payments": {
        "amount_not_negative": "amount_poisha = -1",
        "refunded_not_negative": "refunded_poisha = -1",
    },
    "return_items": {"qty_max": f"qty = {MAX_ITEM_QTY + 1}", "qty_positive": "qty = 0"},
    "refunds": {
        "qty_max": f"qty = {MAX_ITEM_QTY + 1}",
        "qty_positive": "qty = 0",
        "amount_positive": "amount_poisha = 0",
    },
    "payouts": {"amount_positive": "amount_poisha = 0"},
}


async def everything(session: AsyncSession) -> tuple[ShopWorld, str]:
    """At least one row in every table above."""
    world = await make_world(session)
    number, item = await received_parcel(session, world)
    parcel = await parcel_id(session, number)
    await booked(session, world)
    promotions = build_promotions_service(session)
    await promotions.upsert_flash_sale(
        "Test sale", timedelta(days=1), [(world.mine.variant_id, 100, 5, 0)]
    )
    await promotions.create_coupon("GUARD10", "fixed", 1000)
    await fill(session, world.buyer, (world.theirs.variant_id, 1))
    await order(session, world.buyer, "GUARD10")
    await fill(session, world.buyer, (world.theirs.variant_id, 1))
    ids = {
        "return": uuid.uuid4(),
        "parcel": parcel,
        "item": item,
        "seller": world.context.seller_id,
        "user": world.buyer.user_id,
    }
    await session.execute(
        text(
            "INSERT INTO return_requests (id, number, order_id, seller_order_id, seller_id, "
            "user_id, reason, resolution, refund_method) "
            "SELECT :return, 'RT-GUARD', s.order_id, s.id, s.seller_id, :user, 'damaged', "
            "'refund', 'cash' FROM seller_orders s WHERE s.id = :parcel"
        ),
        ids,
    )
    await session.execute(
        text(
            "INSERT INTO return_items (id, return_request_id, order_item_id, qty) "
            "VALUES (gen_random_uuid(), :return, :item, 1)"
        ),
        ids,
    )
    await session.execute(
        text(
            "INSERT INTO refunds (id, order_id, seller_order_id, order_item_id, qty, "
            "amount_poisha, method, reason, created_by) "
            "SELECT gen_random_uuid(), s.order_id, s.id, :item, 1, 100, 'cash', 'test', :user "
            "FROM seller_orders s WHERE s.id = :parcel"
        ),
        ids,
    )
    await session.execute(
        text(
            "INSERT INTO payouts (id, seller_id, amount_poisha, method, account, run_date) "
            "VALUES (gen_random_uuid(), :seller, 100, 'bkash', '{}', '2026-01-05')"
        ),
        ids,
    )
    return world, number


async def test_every_rule_refuses_a_row_that_breaks_it(db_session: AsyncSession) -> None:
    await everything(db_session)
    for table, rules in BREAK.items():
        assert await db_session.scalar(text(f"SELECT count(*) FROM {table}")), table  # noqa: S608
        for name, change in rules.items():
            said = await refused(
                db_session,
                f"UPDATE {table} SET {change} WHERE id IN (SELECT id FROM {table} LIMIT 1)",  # noqa: S608
            )
            assert "violates check constraint" in said, (table, name, said)
    # the most one line may hold is still allowed
    await db_session.execute(text("UPDATE order_items SET qty = :q"), {"q": MAX_ITEM_QTY})


def test_every_rule_of_the_migration_is_in_the_models_and_tested() -> None:
    for table, name, _ in guards.CHECKS:
        names = {
            str(c.name)
            for c in Base.metadata.tables[table].constraints
            if isinstance(c, CheckConstraint)
        }
        assert f"ck_{table}_{name}" in names or name in names, (table, name, names)
        assert name in BREAK[table], f"no test breaks {table}.{name}"


async def test_one_payout_for_a_shop_and_run_day(db_session: AsyncSession) -> None:
    await everything(db_session)
    again = (
        "INSERT INTO payouts (id, seller_id, amount_poisha, method, account, run_date) "
        "SELECT gen_random_uuid(), seller_id, 5, method, account, run_date FROM payouts LIMIT 1"
    )
    assert "uq_payouts_seller_run" in await refused(db_session, again)
    # a failed one may be tried again
    await db_session.execute(text("UPDATE payouts SET status = 'failed'"))
    await db_session.execute(text(again))


async def test_one_invoice_for_an_order(db_session: AsyncSession) -> None:
    await everything(db_session)
    insert = (
        "INSERT INTO invoices (id, order_id, number, totals, issued_at) "
        "SELECT gen_random_uuid(), id, :number, '{}', now() FROM orders "
        "ORDER BY number LIMIT 1"
    )
    await db_session.execute(text("DELETE FROM invoices"))
    await db_session.execute(text(insert), {"number": "INV-GUARD-1"})
    assert "ix_invoices_order_id" in await refused(db_session, insert, number="INV-GUARD-2")


async def test_an_idempotency_key_is_unique_for_each_user(db_session: AsyncSession) -> None:
    insert = (
        "INSERT INTO idempotency_keys (id, key, user_id, request_hash) "
        "VALUES (gen_random_uuid(), 'same-key', :user, 'h')"
    )
    first, second = uuid.uuid4(), uuid.uuid4()
    await db_session.execute(text(insert), {"user": first})
    await db_session.execute(text(insert), {"user": second})  # another user may use the same
    assert "uq_idempotency_keys_user_key" in await refused(db_session, insert, user=first)


async def test_the_ledger_is_never_changed_or_removed(db_session: AsyncSession) -> None:
    await everything(db_session)
    for sql in (
        "UPDATE seller_ledger_entries SET amount_poisha = amount_poisha + 1",
        "DELETE FROM seller_ledger_entries",
    ):
        assert "never changed or removed" in await refused(db_session, sql), sql


@pytest.mark.parametrize(("table", "column", "target"), guards.KEPT_RECORDS)
def test_history_is_not_taken_along(table: str, column: str, target: str) -> None:
    (key,) = Base.metadata.tables[table].columns[column].foreign_keys
    assert (key.column.table.name, key.ondelete) == (target, "RESTRICT")


async def test_removing_an_order_or_a_parcel_is_refused(db_session: AsyncSession) -> None:
    await everything(db_session)
    for table in ("orders", "seller_orders", "return_requests", "shipments"):
        has_children = {
            "orders": "SELECT order_id FROM seller_orders",
            "seller_orders": "SELECT seller_order_id FROM order_items",
            "return_requests": "SELECT return_request_id FROM return_items",
            "shipments": "SELECT shipment_id FROM shipment_events",
        }[table]
        if table == "shipments":
            await db_session.execute(
                text(
                    "INSERT INTO shipment_events (id, shipment_id, status, raw) "
                    "SELECT gen_random_uuid(), id, 'other', '{}' FROM shipments LIMIT 1"
                )
            )
        said = await refused(
            db_session,
            f"DELETE FROM {table} WHERE id IN ({has_children} LIMIT 1)",  # noqa: S608
        )
        assert "violates foreign key constraint" in said or "violates RESTRICT" in said, said
