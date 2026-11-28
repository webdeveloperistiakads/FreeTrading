"""Send one email through the configured provider (the fake one until a real one is set up).

Phase: 7
"""

import asyncio

from app.integrations.email import get_email_provider
from app.workers.celery_app import celery_app


async def deliver_email(to: str, subject: str, text: str) -> None:
    html = "".join(f"<p>{_escape(line)}</p>" for line in text.split("\n") if line.strip())
    await get_email_provider().send(to, subject, html, text)


def _escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@celery_app.task(
    name="email.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def send_email(to: str, subject: str, text: str) -> None:
    asyncio.run(deliver_email(to, subject, text))
