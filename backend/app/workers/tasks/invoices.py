"""Build invoice PDFs.

Phase: 4
"""

import asyncio
import uuid

from app.event_handlers import register_all
from app.workers.celery_app import celery_app
from app.workers.db import task_session


async def run_build(order_id: str) -> str:
    from app.modules.orders.dependencies import build_orders_service

    register_all()
    async with task_session() as session:
        return await build_orders_service(session).build_invoice(uuid.UUID(order_id))


@celery_app.task(
    name="invoices.build_invoice_pdf",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def build_invoice_pdf(order_id: str) -> str:
    """Render the invoice of one order, keep it in private storage and save its key."""
    return asyncio.run(run_build(order_id))
