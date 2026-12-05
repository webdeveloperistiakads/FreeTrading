"""Nothing secret in the logs, signed links that stop working, and the cookie rules.

Phase: 8
"""

import io
import logging
import re
import time
from collections.abc import Iterator
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import JsonFormatter, configure_logging
from app.core.storage_urls import (
    sign_local_download,
    sign_local_upload,
    verify_local_download,
    verify_local_upload,
)
from app.integrations.storage.s3 import S3Storage
from app.workers.tasks.sms import deliver_sms
from tests.factories import DEFAULT_PASSWORD, code_from_sms, create_user, csrf_headers

V = "/api/v1"


@pytest.fixture
def log_text(monkeypatch: pytest.MonkeyPatch) -> Iterator[io.StringIO]:
    """Everything the app logs at any level, written the way production writes it."""
    monkeypatch.setattr(get_settings(), "ENV", "production")
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    old_level = root.level
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)
    yield stream
    root.removeHandler(handler)
    root.setLevel(old_level)


async def test_no_code_password_token_or_phone_is_logged(
    new_client: object,
    db_session: AsyncSession,
    sms_outbox: list[tuple[str, str]],
    log_text: io.StringIO,
) -> None:
    http: httpx.AsyncClient = new_client()  # type: ignore[operator]
    # the app sets the root logger up again when it is built: listen after that
    root = logging.getLogger()
    handler = logging.StreamHandler(log_text)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    try:
        phone = "01712999001"
        r = await http.post(f"{V}/auth/otp/request", json={"phone": phone, "purpose": "signup"})
        assert r.status_code == 200, r.text
        to, message = sms_outbox[-1]
        code = code_from_sms(message)
        await deliver_sms(to, message)  # what the worker does, with the fake provider
        r = await http.post(
            f"{V}/auth/otp/verify", json={"phone": phone, "purpose": "signup", "code": code}
        )
        assert r.status_code == 200, r.text
        signup_token = r.json()["signup_token"]
        password = "Very-Secret-Passw0rd"
        r = await http.post(
            f"{V}/auth/signup",
            json={
                "signup_token": signup_token,
                "name": "Log Test",
                "phone": phone,
                "password": password,
                "accepted_terms": True,
            },
        )
        assert r.status_code == 201, r.text
        secrets = [code, signup_token, password, "01712999001", "1712999001"]
        secrets += [value for value in http.cookies.values() if value]
        r = await http.post(f"{V}/auth/refresh", headers=csrf_headers(http))
        assert r.status_code == 200, r.text
        secrets += [value for value in http.cookies.values() if value]
        user = await create_user(db_session)
        await http.post(
            f"{V}/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
        )
        await http.post(f"{V}/auth/login", json={"identifier": user.phone, "password": "wrong-one"})
        secrets += [DEFAULT_PASSWORD, "wrong-one", str(user.phone)]
        await http.post(f"{V}/webhooks/redx?token=hook-secret-value", json={"x": 1})
        secrets.append("hook-secret-value")
    finally:
        root.removeHandler(handler)

    written = log_text.getvalue()
    assert "fake sms" in written and '"path": "/api/v1/auth/signup"' in written
    leaked = sorted({s for s in secrets if s in written})
    assert not leaked, f"{len(leaked)} secret values are in the log"
    # a random request id (32 hex characters) can hold eleven digits that look like a phone
    searched = re.sub(r'"request_id": "[0-9a-f]{32}"', "", written)
    assert not re.search(r"(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)", searched)


def test_a_failed_task_does_not_log_its_arguments(log_text: io.StringIO) -> None:
    """Celery's own error record carries the task's arguments: an SMS holds the login code."""
    logging.getLogger("celery.app.trace").error(
        "Task %(name)s raised unexpected: %(exc)s",
        {"name": "sms.send_sms", "exc": "TimeoutError()"},
        extra={
            "data": {
                "name": "sms.send_sms",
                "args": "('+8801712999002', 'Your code is 482913')",
                "kwargs": "{'text': '482913'}",
            }
        },
    )
    written = log_text.getvalue()
    assert "sms.send_sms" in written
    assert "482913" not in written and "1712999002" not in written


def test_chatty_libraries_are_kept_quiet() -> None:
    from app.core.logging import configure_logging

    root = logging.getLogger()
    before = (root.handlers[:], root.level)
    try:
        configure_logging(debug=True)
        for name in ("httpx", "botocore", "urllib3"):
            assert logging.getLogger(name).getEffectiveLevel() == logging.WARNING
    finally:
        root.handlers, level = before
        root.setLevel(level)


def _query(url: str) -> dict[str, str]:
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def test_local_signed_links_expire_and_cannot_be_changed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    upload = _query(sign_local_upload("private/a.jpg", "image/jpeg", 300))
    download = _query(sign_local_download("private/a.jpg", "a.jpg", 300))
    up = ("private/a.jpg", "image/jpeg", int(upload["expires"]), upload["sig"])
    down = ("private/a.jpg", "a.jpg", int(download["expires"]), download["sig"])
    assert verify_local_upload(*up) and verify_local_download(*down)
    assert not verify_local_upload("private/b.jpg", *up[1:])
    assert not verify_local_download("private/b.jpg", *down[1:])
    assert not verify_local_download(down[0], down[1], down[2] + 3600, down[3])
    # an upload link is no download link
    assert not verify_local_download(up[0], "a.jpg", up[2], up[3])
    now = time.time()
    monkeypatch.setattr("app.core.storage_urls.time.time", lambda: now + 302)
    assert not verify_local_upload(*up) and not verify_local_download(*down)


async def test_an_expired_download_link_is_refused_by_the_api(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "STORAGE_BACKEND", "local")
    link = sign_local_download("private/a.pdf", "a.pdf", -1)
    parts = urlsplit(link)
    r = await client.get(f"{parts.path}?{parts.query}")
    assert r.status_code == 403 and r.json()["error"]["code"] == "invalid_signature"


async def test_storage_links_carry_the_five_minute_limit() -> None:
    """Signing happens on this machine: no storage service is called."""
    seconds = get_settings().SIGNED_URL_SECONDS
    assert seconds == 300
    storage = S3Storage()
    for link in (
        await storage.presign_get("private/a.pdf", seconds, "a.pdf"),
        await storage.presign_put("private/a.pdf", "application/pdf", seconds),
    ):
        assert _query(link)["X-Amz-Expires"] == "300"
        assert get_settings().S3_PRIVATE_BUCKET in link


async def test_login_cookies_are_secure_httponly_and_lax(
    db_client: httpx.AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "COOKIE_SECURE", True)
    user = await create_user(db_session)
    r = await db_client.post(
        f"{V}/auth/login", json={"identifier": user.phone, "password": DEFAULT_PASSWORD}
    )
    assert r.status_code == 200, r.text
    cookies = {c.split("=", 1)[0]: c.lower() for c in r.headers.get_list("set-cookie")}
    assert set(cookies) == {"freya_access", "freya_refresh", "freya_csrf"}
    for name, value in cookies.items():
        assert "secure" in value and "samesite=lax" in value, name
        assert ("httponly" in value) == (name != "freya_csrf"), name
    assert "path=/api/v1/auth" in cookies["freya_refresh"]
    for token in ("access_token", "refresh_token"):
        assert token not in r.text  # tokens travel in cookies only


async def test_only_the_freya_site_may_read_answers_from_a_browser(
    client: httpx.AsyncClient,
) -> None:
    ask = {"Access-Control-Request-Method": "POST"}
    ours = await client.options(
        f"{V}/auth/login", headers={"Origin": "http://localhost:3000", **ask}
    )
    assert ours.headers["access-control-allow-origin"] == "http://localhost:3000"
    theirs = await client.options(
        f"{V}/auth/login", headers={"Origin": "https://evil.example", **ask}
    )
    assert "access-control-allow-origin" not in theirs.headers


def test_celery_never_writes_its_debug_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    """With DEBUG on, Celery's pool would write the task arguments, login code included."""
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", list(root.handlers))
    level = root.level
    try:
        configure_logging(debug=True)
        for name in ("celery.pool", "celery.worker.strategy", "kombu", "billiard"):
            assert not logging.getLogger(name).isEnabledFor(logging.DEBUG), name
            assert logging.getLogger(name).isEnabledFor(logging.INFO), name
        assert logging.getLogger("freya.sms").isEnabledFor(logging.DEBUG)
    finally:
        root.setLevel(level)
