"""Empty carts nobody touched for 30 days.

Phase: 4
"""

import asyncio

from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def run_expire() -> int:
    from app.modules.cart.dependencies import build_cart_service

    async with task_session() as session:
        return await build_cart_service(session).expire_old_carts()


@celery_app.task(name="cart.expire")
def expire_carts() -> int:
    """Returns how many cart lines were removed."""
    return asyncio.run(run_expire())
