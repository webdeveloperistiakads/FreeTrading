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
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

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


def scrub_text(text: str) -> str:
    """Mask every phone number in a piece of text."""
    return _PHONE_IN_TEXT.sub(lambda m: mask_phone(m.group(0)), text)


def scrub_value(key: str, value: Any) -> Any:
    """Never log passwords, codes or tokens, and never a full phone number."""
    lowered = key.lower()
    if any(part in lowered for part in _SECRET_KEYS):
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


def configure_sentry(dsn: str, environment: str) -> bool:
    """Start Sentry only when SENTRY_DSN is set. Returns True when it started."""
    if not dsn:
        return False
    import sentry_sdk

    def before_send(event: Any, hint: Any) -> Any:
        request = event.get("request") or {}
        for key in ("cookies", "data", "headers", "query_string"):
            request.pop(key, None)
        return event

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=0.0,  # default PII sending is off
        before_send=before_send,
    )
    return True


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
            self.logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                    "user_id": str(user_id) if user_id else None,
                },
            )
            request_id_var.reset(token)
