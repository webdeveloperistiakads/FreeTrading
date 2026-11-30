"""Structured JSON logs with request id.

Phase: 1
"""

import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, cast

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import metrics
from app.core.phone import mask_phone

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_STANDARD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
}
_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_PHONE_IN_TEXT = re.compile(r"(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)")
_SECRET_KEYS = (
    "password",
    "passwd",
    "secret",
    "token",
    "otp",
    "code",
    "authorization",
    "cookie",
    "api_key",
    "signature",
)
# Celery puts a failed task's arguments on its log record: an SMS task carries the code, an email
# task the address and text. SQL parameters can carry hashes. None of them is ever written.
_SECRET_NAMES = ("args", "kwargs", "argsrepr", "kwargsrepr", "params")


_QUIET_LOGGERS = ("httpx", "httpcore", "boto3", "botocore", "urllib3", "s3transfer", "PIL")


# Their debug lines spell out a task's arguments inside the message (an SMS task: the code).
# They never go below INFO, whatever DEBUG says.
_NO_DEBUG_LOGGERS = ("celery", "kombu", "amqp", "billiard")


def scrub_text(text: str) -> str:
    """Mask every phone number in a piece of text."""
    return _PHONE_IN_TEXT.sub(lambda m: mask_phone(m.group(0)), text)


def scrub_value(key: str, value: Any) -> Any:
    """Never log passwords, codes or tokens, and never a full phone number."""
    lowered = key.lower()
    if lowered in _SECRET_NAMES or any(part in lowered for part in _SECRET_KEYS):
        return "[redacted]"
    if isinstance(value, str):
        return scrub_text(value)
    if isinstance(value, dict):
        return {k: scrub_value(str(k), v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub_value(key, v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": scrub_text(record.getMessage()),
            "request_id": request_id_var.get(),
        }
        for key, value in record.__dict__.items():
            if key not in _STANDARD_ATTRS:
                payload[key] = scrub_value(key, value)
        if record.exc_info:
            payload["exception"] = scrub_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(debug: bool = False) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    # Libraries that write request addresses, headers or signatures (courier tokens, signed
    # storage links) into their own info and debug lines.
    for name in _QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in _NO_DEBUG_LOGGERS:
        logging.getLogger(name).setLevel(logging.INFO)


# What Sentry may collect: where it broke, never what a person sent. No cookies, headers, bodies,
# query strings, SQL values, task arguments or local variables (they hold codes and phone numbers).
SENTRY_COLLECTION: dict[str, Any] = {
    "user_info": False,
    "cookies": {"mode": "off"},
    "http_headers": {"request": {"mode": "off"}},
    "http_bodies": [],
    "url_query_params": {"mode": "off"},
    "database_query_data": False,
    "queues": False,
    "stack_frame_variables": False,
}


def clean_sentry_event(event: Any, hint: Any = None) -> Any:
    """The last look at an event before it leaves the machine."""
    request = event.get("request") or {}
    for key in ("cookies", "data", "headers", "query_string", "env"):
        request.pop(key, None)
    for key in ("extra", "breadcrumbs", "user"):
        event.pop(key, None)
    for item in (event.get("exception") or {}).get("values") or []:
        if isinstance(item.get("value"), str):
            item["value"] = scrub_text(item["value"])
    entry = event.get("logentry") or {}
    for key in ("params", "formatted"):
        entry.pop(key, None)
    if isinstance(entry.get("message"), str):
        entry["message"] = scrub_text(entry["message"])
    return event


def configure_sentry(dsn: str, environment: str) -> bool:
    """Start Sentry only when SENTRY_DSN is set. Returns True when it started."""
    if not dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=0.0,
        max_breadcrumbs=0,
        data_collection=cast(Any, SENTRY_COLLECTION),
        before_send=clean_sentry_event,
    )
    return True


def _route_of(scope: Scope) -> str:
    """The route's pattern ("/api/v1/orders/{number}"), never the address that was asked for."""
    found = scope.get("fastapi", {}).get("effective_route_context") or scope.get("route")
    return getattr(found, "path", None) or "unmatched"


class RequestIdMiddleware:
    """Reads or creates X-Request-ID, logs every request, adds the id to the response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.logger = logging.getLogger("freya.access")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        incoming = Headers(scope=scope).get("x-request-id", "")
        request_id = incoming if _SAFE_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        state: dict[str, Any] = scope.setdefault("state", {})
        state["request_id"] = request_id
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            # request.state.user_id is set by the auth dependency (Phase 2).
            user_id = state.get("user_id")
            took = time.perf_counter() - started
            metrics.observe_request(scope["method"], _route_of(scope), status, took)
            self.logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round(took * 1000, 2),
                    "user_id": str(user_id) if user_id else None,
                },
            )
            request_id_var.reset(token)
