"""One SMS provider for any gateway with an HTTP API, set up by settings only.

docs/sms-setup.md explains every setting. Nothing here ever logs or raises a key, a password,
a phone number or a message text.

Phase: 9
"""

import json
import re
from typing import Any
from urllib.parse import parse_qsl

import httpx

from app.core.sms_config import PHONE_FORMATS, HttpSmsConfig
from app.integrations.sms.base import SmsError, SmsNetworkError, SmsProvider

REFERENCE_LENGTH = 20  # the longest id some gateways accept
_SHOWN_ANSWER = 200


def format_phone(phone: str, style: str) -> str:
    """+8801712345678 as the gateway wants it."""
    national = "".join(c for c in phone if c.isdigit()).removeprefix("880").removeprefix("0")
    return {"plus880": "+880", "880": "880", "local01": "0"}[style] + national


def _look_up(data: Any, path: str) -> Any:
    """data["a"][0]["b"] for the path "a.0.b", or None."""
    for key in path.split("."):
        if isinstance(data, dict):
            data = data.get(key)
        elif isinstance(data, list) and key.isdigit() and int(key) < len(data):
            data = data[int(key)]
        else:
            return None
    return data


def _plain(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def succeeded(body: str, match: str) -> bool:
    """match is "field=value" for a JSON answer (the field may be dotted), or else a text the
    answer must contain."""
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    path, separator, wanted = match.partition("=")
    if separator and isinstance(data, dict | list):
        found = _look_up(data, path.strip())
        return found is not None and _plain(found).lower() == wanted.strip().lower()
    return match in body


class HttpSmsProvider(SmsProvider):
    def __init__(
        self, config: HttpSmsConfig, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.config = config
        self.transport = transport

    def request(self, phone: str, text: str, reference: str) -> dict[str, Any]:
        """The arguments of the one HTTP call."""
        c = self.config
        fields = dict(parse_qsl(c.extra_fields, keep_blank_values=True))
        fields[c.field_to] = format_phone(phone, c.phone_format)
        fields[c.field_message] = text
        if c.sender_id:
            fields[c.field_sender] = c.sender_id
        if c.field_reference and reference:
            fields[c.field_reference] = reference[:REFERENCE_LENGTH]
        query: dict[str, str] = {}
        headers = {"Accept": "application/json"}
        call: dict[str, Any] = {"method": c.method, "headers": headers}
        if c.auth_style == "header_bearer":
            headers["Authorization"] = f"Bearer {c.api_key}"
        elif c.auth_style == "basic":
            call["auth"] = httpx.BasicAuth(c.username, c.password)
        elif c.auth_style == "body":
            fields[c.field_api_key] = c.api_key
        else:
            query[c.field_api_key] = c.api_key
        if c.method == "GET":
            query.update(fields)
        else:
            call["json" if c.body_format == "json" else "data"] = fields
        # keeps any parameters already written into the address
        call["url"] = httpx.URL(c.url).copy_merge_params(query) if query else httpx.URL(c.url)
        return call

    def _safe(self, answer: str, phone: str, text: str) -> str:
        """The start of the gateway's answer with everything private blanked out: some gateways
        repeat the request, key included."""
        c = self.config
        private = [c.api_key, c.password, c.username, text, phone]
        private += [format_phone(phone, style) for style in PHONE_FORMATS]
        for value in sorted((v for v in private if len(v) >= 3), key=len, reverse=True):
            answer = answer.replace(value, "***")
        # login codes and numbers quoted in any other form
        answer = re.sub(r"\d{4,}", "***", answer)
        return " ".join(answer.split())[:_SHOWN_ANSWER]

    async def send(self, phone: str, text: str, reference: str = "") -> str | None:
        problems = self.config.problems()
        if problems:
            raise SmsError(f"SMS settings are not complete: {'; '.join(problems)}")
        try:
            async with httpx.AsyncClient(
                timeout=self.config.timeout_seconds, transport=self.transport
            ) as client:
                response = await client.request(**self.request(phone, text, reference))
        # "from None" below: the original error carries the address, which may hold the key
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as exc:
            raise SmsNetworkError(f"could not connect ({type(exc).__name__})") from None
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            raise SmsError(
                f"no clear answer from the gateway ({type(exc).__name__}); not sent again "
                "because it may have gone out",
                maybe_sent=True,
            ) from None
        body = response.text
        if not response.is_success or not succeeded(body, self.config.success_match):
            answer = self._safe(body, phone, text)
            raise SmsError(f"gateway answered {response.status_code}: {answer}")
        if not self.config.message_id_field:
            return None
        try:
            found = _look_up(response.json(), self.config.message_id_field)
        except ValueError:
            return None
        return None if found is None else str(found)[:128]
