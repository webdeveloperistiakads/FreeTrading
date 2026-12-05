"""Send OTP, order and other SMS.

Phase: 2, 9

Rules:
  - A text is tried again (3 times, waiting longer each time) only when the gateway was never
    reached. A gateway that said no, or that did not answer after getting the request, is not
    asked again, so nobody gets the same text twice.
  - After 3 failures in a row of the main gateway the fallback (SMS_FALLBACK_PROVIDER) is used.
    The main gateway is tried again once it has been left alone for 10 minutes.
  - Every text is written to the SMS log. A log that cannot be written never stops a text.
"""

import asyncio
import logging
import uuid

from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.redis import get_redis
from app.integrations.sms import get_sms_provider
from app.integrations.sms.base import SmsError, SmsNetworkError
from app.integrations.sms.parts import sms_parts
from app.workers.celery_app import celery_app
from app.workers.db import task_session

logger = logging.getLogger("freya.sms")

MAX_RETRIES = 3
RETRY_SECONDS = 5  # then 10, then 20: a login code lives 5 minutes
SWITCH_AFTER = 3
FAILURE_MEMORY_SECONDS = 10 * 60


def _failures_key(provider: str) -> str:
    return f"sms:failures:{provider}"


async def _failures(provider: str) -> int:
    try:
        return int(await get_redis().get(_failures_key(provider)) or 0)
    except RedisError:
        return 0


async def _note_result(provider: str, ok: bool) -> int:
    """Count failures in a row. Returns the count."""
    try:
        redis = get_redis()
        if ok:
            await redis.delete(_failures_key(provider))
            return 0
        count = int(await redis.incr(_failures_key(provider)))
        await redis.expire(_failures_key(provider), FAILURE_MEMORY_SECONDS)
        return count
    except RedisError:
        return 0


async def _log_started(
    message_id: uuid.UUID, phone: str, template: str, parts: int, provider: str
) -> bool:
    from app.modules.notifications.dependencies import build_notifications_service

    try:
        async with task_session() as session:
            return await build_notifications_service(session).sms_started(
                message_id, phone=phone, template=template, parts=parts, provider=provider
            )
    except Exception as exc:  # a login code matters more than its log line
        logger.warning("sms log not written", extra={"error": type(exc).__name__})
        return True


async def _log_attempt(
    message_id: uuid.UUID,
    status: str,
    provider: str,
    error: str | None = None,
    provider_message_id: str | None = None,
) -> None:
    from app.modules.notifications.dependencies import build_notifications_service

    try:
        async with task_session() as session:
            await build_notifications_service(session).sms_attempted(
                message_id,
                status=status,  # type: ignore[arg-type]
                provider=provider,
                error=error,
                provider_message_id=provider_message_id,
            )
    except Exception as exc:
        logger.warning("sms log not written", extra={"error": type(exc).__name__})


async def deliver_sms(
    phone: str,
    text: str,
    template: str = "other",
    message_id: uuid.UUID | None = None,
    *,
    last_try: bool = True,
) -> None:
    """One try. Raises SmsNetworkError when it should be tried again, SmsError when it failed."""
    settings = get_settings()
    message_id = message_id or uuid.uuid4()
    primary, fallback = settings.SMS_PROVIDER, settings.SMS_FALLBACK_PROVIDER
    provider = primary
    if fallback and await _failures(primary) >= SWITCH_AFTER:
        provider = fallback
    parts = sms_parts(text)
    about = {"phone": phone, "template": template, "parts": parts}
    if not await _log_started(message_id, phone, template, parts, provider):
        logger.info("sms already sent, not sending again", extra=about)
        return
    while True:
        try:
            provider_id = await get_sms_provider(provider).send(phone, text, message_id.hex)
            break
        except Exception as exc:
            error = (
                exc
                if isinstance(exc, SmsError)
                # unknown error: its words are not trusted, and the text may have gone out
                else SmsError(f"sending failed ({type(exc).__name__})", maybe_sent=True)
            )
            count = await _note_result(provider, ok=False)
            if provider == primary and fallback and count >= SWITCH_AFTER:
                logger.warning(
                    "switching to the fallback sms provider",
                    extra={**about, "failures": count, "fallback": fallback},
                )
                if not error.maybe_sent:
                    await _log_attempt(message_id, "queued", provider, error.reason)
                    provider = fallback
                    continue
            retry = isinstance(error, SmsNetworkError) and not last_try
            await _log_attempt(message_id, "queued" if retry else "failed", provider, error.reason)
            # docs/monitoring.md counts "sms failed" for the failed SMS alert
            logger.log(
                logging.WARNING if retry else logging.ERROR,
                "sms will be tried again" if retry else "sms failed",
                extra={**about, "provider": provider, "error": error.reason},
            )
            raise error from None
    await _note_result(provider, ok=True)
    await _log_attempt(message_id, "sent", provider, provider_message_id=provider_id)
    logger.info("sms sent", extra={**about, "provider": provider})


@celery_app.task(name="sms.send_sms", bind=True, max_retries=MAX_RETRIES)
def send_sms(self, phone: str, text: str, template: str = "other") -> None:  # type: ignore[no-untyped-def]
    # the task id stays the same across retries, so it names the row in the SMS log
    message_id = uuid.UUID(self.request.id) if self.request.id else uuid.uuid4()
    tried = self.request.retries
    try:
        asyncio.run(deliver_sms(phone, text, template, message_id, last_try=tried >= MAX_RETRIES))
    except SmsNetworkError as exc:
        if tried >= MAX_RETRIES:
            raise
        raise self.retry(exc=exc, countdown=RETRY_SECONDS * 2**tried) from None
