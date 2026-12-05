"""What a large database broke or slowed down (docs/db-performance.md).

Phase: D2
"""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.repository import CatalogRepository
from app.modules.ledger.repository import LedgerRepository

# the most arguments one statement may carry with asyncpg
ARGUMENT_LIMIT = 32_767


async def test_a_long_report_may_pass_more_variants_than_a_statement_takes_arguments(
    db_session: AsyncSession,
) -> None:
    ids = [uuid.uuid4() for _ in range(ARGUMENT_LIMIT + 1)]
    assert await CatalogRepository(db_session).variant_category_ids(ids) == {}


async def test_the_payout_run_may_check_more_deliveries_than_that_too(
    db_session: AsyncSession,
) -> None:
    ids = [uuid.uuid4() for _ in range(ARGUMENT_LIMIT + 1)]
    assert await LedgerRepository(db_session).sale_recorded(ids) == set()


async def test_the_search_indexes_exist(db_session: AsyncSession) -> None:
    names = set(
        (
            await db_session.execute(
                text("SELECT indexname FROM pg_indexes WHERE schemaname = current_schema()")
            )
        ).scalars()
    )
    assert {
        "ix_orders_number_trgm",
        "ix_orders_ship_phone_trgm",
        "ix_seller_orders_number_trgm",
        "ix_users_name_trgm",
        "ix_users_phone_trgm",
        "ix_users_email_trgm",
        "ix_products_status_created",
        "ix_payments_status_created",
    } <= names
