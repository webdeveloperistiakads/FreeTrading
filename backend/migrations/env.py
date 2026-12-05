"""Alembic setup.

Phase: 1
"""

import asyncio
import importlib
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.database import Base
from app.core.partitions import is_internal_table

# Every module's models must be imported here so autogenerate sees all tables.
# New module: add its models path to this list.
MODEL_MODULES = [
    "app.core.idempotency",
    "app.modules.auth.models",
    "app.modules.locations.models",
    "app.modules.users.models",
    "app.modules.catalog.models",
    "app.modules.search.models",
    "app.modules.promotions.models",
    "app.modules.cart.models",
    "app.modules.checkout.models",
    "app.modules.orders.models",
    "app.modules.shipping.models",
    "app.modules.payments.models",
    "app.modules.returns.models",
    "app.modules.sellers.models",
    "app.modules.ledger.models",
    "app.modules.pharmacy.models",
    "app.modules.engagement.models",
    "app.modules.support.models",
    "app.modules.content.models",
    "app.modules.invoices.models",
    "app.modules.notifications.models",
    "app.modules.admin.models",
    "app.modules.webhooks.models",
]
for module_path in MODEL_MODULES:
    importlib.import_module(module_path)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata
# the owner role when one is set (it may create and change tables), else the only role there is
DATABASE_URL = get_settings().DATABASE_MIGRATE_URL or get_settings().DATABASE_URL


def include_name(name: str | None, type_: str, parent_names: object) -> bool:
    """Partitions and the tables a migration kept are in the database but in no model."""
    return not (type_ == "table" and name is not None and is_internal_table(name))


def run_migrations_offline() -> None:
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection, target_metadata=target_metadata, include_name=include_name
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(DATABASE_URL)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
