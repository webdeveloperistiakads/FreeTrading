"""One error format for the whole API and the exception handlers.

Phase: 1
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.db_limits import BUSY_SQLSTATES
from app.core.logging import request_id_var

logger = logging.getLogger("freya.errors")

_HTTP_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    410: "gone",
    429: "rate_limited",
}


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}
    request_id: str | None = None


class ErrorResponse(BaseModel):
    """The one error shape of the whole API."""

    error: ErrorBody


# Shared OpenAPI documentation for the error answers every endpoint can give.
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status: {"model": ErrorResponse, "description": description}
    for status, description in {
        400: "Bad input",
        401: "Not logged in",
        403: "Not allowed",
        404: "Not found",
        409: "Conflict (duplicate or wrong state)",
        422: "Validation error",
        429: "Rate limited (see Retry-After)",
        500: "Unknown error",
    }.items()
}


class AppError(Exception):
    """Base class for every error the API raises on purpose."""

    def __init__(
        self,
        code: str = "app_error",
        message: str = "Something went wrong.",
        status_code: int = 400,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.headers = headers or {}


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None) or request_id_var.get()


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response = JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
                "request_id": request_id,
            }
        },
        headers=headers,
    )
    if request_id:
        response.headers["X-Request-ID"] = request_id
    return response


async def app_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101
    response = error_response(
        request, exc.status_code, exc.code, exc.message, exc.details, exc.headers
    )
    if exc.code == "session_expired":
        # the login behind these cookies is over (signed out, blocked, expired): take them away,
        # so the browser stops asking with them
        from app.core.security import clear_auth_cookies

        clear_auth_cookies(response)
    return response


async def http_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    return error_response(
        request, exc.status_code, code, str(exc.detail), headers=dict(exc.headers or {})
    )


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    fields = [
        {
            "field": ".".join(str(part) for part in err["loc"]),
            "message": err["msg"],
            "type": err["type"],
        }
        for err in exc.errors()
    ]
    return error_response(
        request, 422, "validation_error", "The request is not valid.", {"fields": fields}
    )


async def database_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """A query stopped by one of the database limits, or a deadlock: the client may try again."""
    assert isinstance(exc, DBAPIError)  # noqa: S101
    state = getattr(exc.orig, "sqlstate", None)
    if state not in BUSY_SQLSTATES:
        return await unhandled_error_handler(request, exc)
    logger.warning("database busy", extra={"sqlstate": state})
    return error_response(
        request,
        503,
        "database_busy",
        "We are very busy just now. Please try again in a moment.",
        headers={"Retry-After": "2"},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error", exc_info=exc)
    return error_response(request, 500, "internal_error", "Something went wrong on our side.")


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(DBAPIError, database_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
