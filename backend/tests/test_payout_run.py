"""The payout run beside everything else: short transactions, one shop at a time.

Real committed transactions on several connections (no rolled back test session).

Phase: D (payout locks)
"""

import asyncio
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db_limits import BUSY_SQLSTATES
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.ledger.service import LedgerService
from app.modules.returns.dependencies import build_returns_service
from app.modules.returns.schemas import RefundIn
from tests.factories.checkout import advance
from tests.factories.money import TO_DOOR, parcel_id, placed, staff
from tests.factories.seller import make_world

Maker = async_sessionmaker[AsyncSession]
REFUNDS = 30
SHOPS = 150
BALANCE = 10_000_000


async def prepare(maker: Maker) -> dict[str, Any]:
    """30 delivered parcels that no ledger knows yet (the backlog), and many shops owed money."""
    async with maker() as session:
        world = await make_world(session)
        admin = await staff(session)
        await session.execute(
            text("UPDATE product_variants SET stock = 1000 WHERE id = :v"),
            {"v": world.mine.variant_id},
        )
        lines = []
        for _ in range(REFUNDS):
            number = await placed(session, world)
            await advance(session, number, *TO_DOOR)
            row = (
                await session.execute(
                    text(
                        "SELECT id, line_total_poisha FROM order_items WHERE seller_order_id = :p"
                    ),
                    {"p": await parcel_id(session, number)},
                )
            ).one()
            lines.append((number, row[0], row[1]))
        # many more shops with money and a verified account, so that the run takes a while
        for n in range(SHOPS):
            shop = uuid.uuid4()
            values = {"s": shop, "slug": f"paid-{n}", "balance": BALANCE, "ref": f"t:{shop}"}
            await session.execute(
                text(
                    "INSERT INTO sellers (id, name, slug, status, is_active) "
                    "VALUES (:s, :slug, :slug, 'active', true)"
                ),
                values,
            )
            await session.execute(
                text(
                    "INSERT INTO seller_payout_accounts (id, seller_id, type, account_name, "
                    "account_number, is_default, verified_at) VALUES (gen_random_uuid(), :s, "
                    "'bkash', :slug, '+8801700000000', true, now())"
                ),
                values,
            )
            await session.execute(
                text(
                    "INSERT INTO seller_ledger_entries (id, seller_id, type, amount_poisha, "
                    "available_at, ref) "
                    "VALUES (gen_random_uuid(), :s, 'adjustment', :balance, now(), :ref)"
                ),
                values,
            )
        await session.commit()
    return {"lines": lines, "admin": admin, "seller": world.context.seller_id}


async def retried(maker: Maker, action: Any) -> Any:
    """Run one request's work in its own transaction, again while the database says busy."""
    for attempt in range(8):
        async with maker() as session:
            try:
                result = await action(session)
                await session.commit()
                return result
            except DBAPIError as exc:
                await session.rollback()
                code = getattr(exc.orig, "sqlstate", None)
                # a deadlock is a failure here, not something to try again
                if code not in BUSY_SQLSTATES - {"40P01"}:
                    raise
                await asyncio.sleep(0.1 * (attempt + 1))
    raise AssertionError("still busy after 8 tries")


async def run_payout(maker: Maker, admin: Any) -> int:
    result = await retried(maker, lambda s: build_ledger_service(s).run_payouts(admin))
    return int(result.created)


async def one_refund(maker: Maker, admin: Any, line: tuple[str, uuid.UUID, int]) -> None:
    number, item, amount = line
    data = RefundIn(
        seller_order_number=number,
        order_item_id=item,
        qty=1,
        amount_poisha=amount,
        method="cash",
        reason="came back",
        item_returned=True,
    )
    key = uuid.uuid4().hex
    made = await retried(maker, lambda s: build_returns_service(s).create(data, admin, key))
    await retried(maker, lambda s: build_returns_service(s).process(made.id, "REF-1", admin))


async def value(maker: Maker, sql: str) -> Any:
    async with maker() as session:
        return await session.scalar(text(sql))


async def check_books(maker: Maker) -> None:
    twice = (
        "SELECT count(*) FROM (SELECT seller_id, run_date FROM payouts "
        "WHERE status <> 'failed' GROUP BY 1, 2 HAVING count(*) > 1) x"
    )
    assert await value(maker, twice) == 0
    unmatched = (
        "SELECT count(*) FROM payouts p LEFT JOIN seller_ledger_entries l "
        "ON l.ref = 'payout:' || p.id WHERE l.amount_poisha IS DISTINCT FROM -p.amount_poisha"
    )
    assert await value(maker, unmatched) == 0
    paid = "SELECT coalesce(sum(amount_poisha), 0) FROM payouts"
    booked = (
        "SELECT coalesce(sum(amount_poisha), 0) FROM seller_ledger_entries WHERE type = 'payout'"
    )
    assert await value(maker, booked) == -(await value(maker, paid))


async def test_refunds_go_through_while_a_payout_run_works_off_a_backlog(app_db: Maker) -> None:
    world = await prepare(app_db)
    admin = world["admin"]
    results = await asyncio.gather(
        run_payout(app_db, admin),
        run_payout(app_db, admin),
        *(one_refund(app_db, admin, line) for line in world["lines"]),
    )
    created = results[0] + results[1]
    assert created >= SHOPS

    assert await value(app_db, "SELECT count(*) FROM refunds WHERE status = 'processed'") == REFUNDS
    refunded = "SELECT sum(amount_poisha) FROM refunds"
    charged = "SELECT sum(amount_poisha) FROM seller_ledger_entries WHERE type = 'refund'"
    assert await value(app_db, charged) == -(await value(app_db, refunded))
    assert await value(app_db, charged.replace("sum(amount_poisha)", "count(*)")) == REFUNDS
    sales = "SELECT count(*) FROM seller_ledger_entries WHERE type = 'sale'"
    assert await value(app_db, sales) == REFUNDS  # each parcel of the backlog booked once
    assert await value(app_db, "SELECT count(*) FROM payouts") == created
    await check_books(app_db)

    assert await run_payout(app_db, admin) == 0  # a second run pays nobody twice


async def test_a_run_that_stopped_halfway_is_finished_by_the_next_one(
    app_db: Maker, monkeypatch: pytest.MonkeyPatch
) -> None:
    world = await prepare(app_db)
    admin = world["admin"]
    original = LedgerService._payout_for
    paid = 0

    async def breaks(self: LedgerService, *args: Any) -> Any:
        nonlocal paid
        if paid == 10:
            raise RuntimeError("the server stopped")
        payout = await original(self, *args)
        paid += payout is not None
        return payout

    monkeypatch.setattr(LedgerService, "_payout_for", breaks)
    with pytest.raises(RuntimeError):
        await run_payout(app_db, admin)
    assert await value(app_db, "SELECT count(*) FROM payouts") == 10  # these stay
    audit = "SELECT after->>'finished' FROM audit_logs WHERE action = 'payout.run'"
    assert await value(app_db, audit) == "false"

    monkeypatch.setattr(LedgerService, "_payout_for", original)
    rest = await run_payout(app_db, admin)
    assert rest >= SHOPS - 10
    assert await value(app_db, "SELECT count(*) FROM payouts") == 10 + rest
    await check_books(app_db)


async def test_a_busy_shop_does_not_stop_the_others(app_db: Maker) -> None:
    world = await prepare(app_db)
    async with app_db() as holder:
        busy = await holder.scalar(text("SELECT id FROM sellers WHERE slug = 'paid-3'"))
        await holder.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"ledger:{busy}"},
        )
        async with app_db() as session:
            connection_timeout = text("SET LOCAL lock_timeout = '200ms'")
            service = build_ledger_service(session)
            begin = service.repo.lock_seller

            async def quick(seller_id: uuid.UUID) -> None:
                await session.execute(connection_timeout)
                await begin(seller_id)

            service.repo.lock_seller = quick  # type: ignore[method-assign]
            result = await service.run_payouts(world["admin"])
            await session.commit()
        await holder.rollback()
    assert result.created >= SHOPS - 1
    assert await value(app_db, f"SELECT count(*) FROM payouts WHERE seller_id = '{busy}'") == 0  # noqa: S608
    assert await run_payout(app_db, world["admin"]) == 1  # the next run pays it
