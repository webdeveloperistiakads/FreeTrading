"""Send OTP and order SMS.

Phase: 2
"""

import asyncio
import logging

from app.core.config import get_settings
from app.integrations.sms import get_sms_provider
from app.workers.celery_app import celery_app

logger = logging.getLogger("freya.sms")


async def deliver_sms(phone: str, text: str) -> None:
    """Send with the main provider. If it fails and a fallback is set, try the fallback."""
    try:
        try:
            await get_sms_provider().send(phone, text)
        except Exception:
            fallback = get_settings().SMS_FALLBACK_PROVIDER
            if not fallback:
                raise
            logger.warning("main sms provider failed, using fallback", extra={"phone": phone})
            await get_sms_provider(fallback).send(phone, text)
    except Exception as exc:
        # docs/monitoring.md counts these two lines for the failed SMS alert
        logger.error("sms failed", extra={"phone": phone, "error": type(exc).__name__})
        raise
    logger.info("sms sent", extra={"phone": phone})


@celery_app.task(
    name="sms.send_sms",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def send_sms(phone: str, text: str) -> None:
    asyncio.run(deliver_sms(phone, text))
