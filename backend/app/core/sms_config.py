"""The settings of one HTTP SMS gateway (used by core/config.py and the provider).

Phase: 9
"""

from dataclasses import dataclass

METHODS = ("GET", "POST")
AUTH_STYLES = ("query", "header_bearer", "basic", "body")
PHONE_FORMATS = ("plus880", "880", "local01")
BODY_FORMATS = ("form", "json")


@dataclass(frozen=True)
class HttpSmsConfig:
    url: str
    method: str = "POST"
    auth_style: str = "body"
    body_format: str = "form"
    field_api_key: str = "api_key"
    field_sender: str = "sender_id"
    field_to: str = "to"
    field_message: str = "message"
    field_reference: str = ""
    extra_fields: str = ""  # fixed fields the gateway wants, as "type=text&label=transactional"
    api_key: str = ""
    sender_id: str = ""
    username: str = ""
    password: str = ""
    success_match: str = ""
    message_id_field: str = ""
    phone_format: str = "880"
    timeout_seconds: float = 10

    def problems(self) -> list[str]:
        """Why this configuration cannot send. Names settings, never their values."""
        found = []
        if not self.url.startswith(("http://", "https://")):
            found.append("HTTP_URL must be a full http(s) address")
        for name, value, allowed in (
            ("HTTP_METHOD", self.method, METHODS),
            ("HTTP_AUTH_STYLE", self.auth_style, AUTH_STYLES),
            ("HTTP_BODY_FORMAT", self.body_format, BODY_FORMATS),
            ("PHONE_FORMAT", self.phone_format, PHONE_FORMATS),
        ):
            if value not in allowed:
                found.append(f"{name} must be one of {', '.join(allowed)}")
        if not self.success_match:
            found.append("SUCCESS_MATCH is needed (without it a refused text would count as sent)")
        if self.auth_style == "basic":
            if not (self.username and self.password):
                found.append("USERNAME and PASSWORD are needed for basic")
        elif not self.api_key:
            found.append("API_KEY is needed")
        if self.auth_style == "body" and self.method == "GET":
            found.append("HTTP_AUTH_STYLE=body needs HTTP_METHOD=POST (use query with GET)")
        return found
