"""How long a payout run takes with a backlog, and what 30 refunds beside it have to wait.

    uv run python -m scripts.with_database freya_scale -- uv run python -m scripts.db_payout_bench

On a throwaway database filled by scripts.db_seed_scale (many delivered parcels have no ledger
entry there: that is the backlog). Run it on two fresh copies to compare two versions of the code.

Phase: D (payout locks)
"""

import asyncio
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db_limits import BUSY_SQLSTATES
from app.core.permissions import Role
from app.event_handlers import register_all
from app.modules.admin.schemas import Staff
from app.modules.ledger.dependencies import build_ledger_service
from app.modules.returns.dependencies import build_returns_service
from app.modules.returns.schemas import RefundIn
from app.modules.users.dependencies import build_users_service
from app.workers.db import task_session
from scripts.with_database import is_throwaway

REFUNDS = 30
GIVE_UP_AFTER = 900.0
busy: list[str] = []


async def retried(action: Callable[[AsyncSession], Awaitable[Any]]) -> Any:
    began = time.perf_counter()
    while True:
        try:
            async with task_session() as session:
                return await action(session)
        except DBAPIError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if code not in BUSY_SQLSTATES or time.perf_counter() - began > GIVE_UP_AFTER:
                raise
            busy.append(str(code))
            await asyncio.sleep(1)


async def run() -> None:
    register_all()
    async with task_session() as session:
        user = await build_users_service(session).create_user(
            name="Bench Admin",
            phone=f"+88016{uuid.uuid4().int % 10**8:08d}",
            email=None,
            password="load-test-password-1",  # noqa: S106 (a throwaway database)  # nosec B106
            phone_verified=True,
            roles=[Role.ADMIN],
        )
        admin = Staff(user_id=user.id, role="admin", ip="127.0.0.1")
        backlog = await session.scalar(
            text(
                "SELECT count(*) FROM seller_orders s WHERE s.status = 'delivered' "
                "AND s.cash_collected_at > now() - interval '120 days' AND NOT EXISTS (SELECT 1 "
                "FROM seller_ledger_entries l WHERE l.seller_order_id = s.id AND l.type = 'sale')"
            )
        )
        # booked parcels of the biggest shops: their refunds need the same locks as the run
        lines = (
            await session.execute(
                text(
                    "SELECT DISTINCT ON (o.id) s.number, i.id, i.qty, i.line_total_poisha "
                    "FROM order_items i JOIN seller_orders s ON s.id = i.seller_order_id "
                    "JOIN orders o ON o.id = s.order_id WHERE s.status = 'delivered' "
                    "AND o.payment_method = 'cod' AND NOT EXISTS (SELECT 1 FROM refunds r "
                    "WHERE r.order_id = o.id) ORDER BY o.id, i.id LIMIT :n"
                ),
                {"n": REFUNDS},
            )
        ).all()
    waits: list[float] = []
    failed = 0
    done_during_run = 0
    run_done = asyncio.Event()

    async def refund(line: Any) -> None:
        nonlocal failed, done_during_run
        number, item, qty, amount = line
        data = RefundIn(
            seller_order_number=number,
            order_item_id=item,
            qty=qty,
            amount_poisha=amount,
            method="cash",
            reason="payout bench",
            item_returned=True,
        )
        key = uuid.uuid4().hex
        began = time.perf_counter()
        try:
            made = await retried(lambda s: build_returns_service(s).create(data, admin, key))
            await retried(lambda s: build_returns_service(s).process(made.id, "BENCH", admin))
        except Exception as exc:
            failed += 1
            print(f"RESULT refund failed: {type(exc).__name__}")
            return
        waits.append(time.perf_counter() - began)
        done_during_run += not run_done.is_set()

    async def payout() -> tuple[float, int]:
        began = time.perf_counter()
        result = await retried(lambda s: build_ledger_service(s).run_payouts(admin))
        run_done.set()
        return time.perf_counter() - began, result.created

    async def refunds_later() -> None:
        await asyncio.sleep(3)  # let the run get going
        gate = asyncio.Semaphore(10)

        async def one(line: Any) -> None:
            async with gate:
                await refund(line)

        await asyncio.gather(*(one(line) for line in lines))

    (seconds, created), _ = await asyncio.gather(payout(), refunds_later())
    async with task_session() as session:
        twice = await session.scalar(
            text(
                "SELECT count(*) FROM (SELECT seller_id, run_date FROM payouts WHERE status <> "
                "'failed' GROUP BY 1, 2 HAVING count(*) > 1) x"
            )
        )
    waits.sort()
    print(f"RESULT backlog={backlog} run_seconds={seconds:.1f} payouts={created} doubles={twice}")
    print(
        f"RESULT refunds={len(waits)}/{len(lines)} failed={failed} "
        f"done_while_running={done_during_run} busy_retries={len(busy)} "
        f"median_s={waits[len(waits) // 2] if waits else 0:.2f} "
        f"worst_s={waits[-1] if waits else 0:.2f}"
    )


def main() -> None:
    settings = get_settings()
    name = make_url(settings.DATABASE_URL).database or ""
    if settings.ENV != "development" or not is_throwaway(name):
        raise SystemExit(f"Refusing: run it through scripts.with_database, not on {name}")
    asyncio.run(run())


if __name__ == "__main__":
    main()
