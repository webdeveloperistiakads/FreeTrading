"""Errors raised by auth.

Phase: 2
"""

from app.core.errors import AppError

OTP_BLOCK_MINUTES = 10


class AuthError(AppError):
    """Base error for the auth module."""


class WrongCode(AuthError):
    def __init__(self, attempts_left: int) -> None:
        super().__init__(
            "wrong_code",
            f"That code is not right. You have {attempts_left} tries left.",
            400,
            {"attempts_left": attempts_left},
        )


class CodeExpired(AuthError):
    def __init__(self) -> None:
        super().__init__("code_expired", "This code has expired. Please ask for a new one.", 400)


class TooManyTries(AuthError):
    def __init__(self, retry_after_seconds: int = OTP_BLOCK_MINUTES * 60) -> None:
        super().__init__(
            "too_many_tries",
            f"Too many tries. Please wait {OTP_BLOCK_MINUTES} minutes.",
            429,
            {"retry_after_seconds": retry_after_seconds},
            headers={"Retry-After": str(retry_after_seconds)},
        )


class InvalidSignupToken(AuthError):
    def __init__(self) -> None:
        super().__init__(
            "invalid_signup_token",
            "Your phone check has expired. Please verify your phone number again.",
            400,
        )


class WrongPassword(AuthError):
    def __init__(self) -> None:
        super().__init__("wrong_password", "Wrong password. Try again or log in with a code.", 401)


class NoPassword(AuthError):
    def __init__(self) -> None:
        super().__init__(
            "no_password", "This account has no password yet. Log in with a code instead.", 400
        )


class NotLoggedIn(AuthError):
    def __init__(self) -> None:
        super().__init__("not_logged_in", "Please log in to continue.", 401)


class TokenExpiredError(AuthError):
    """The access token ran out. The site answers by calling /auth/refresh once."""

    def __init__(self) -> None:
        super().__init__("token_expired", "Your session needs a refresh.", 401)


class SessionEnded(AuthError):
    def __init__(self) -> None:
        super().__init__("session_expired", "Your session has ended. Please log in again.", 401)


class Forbidden(AuthError):
    def __init__(self) -> None:
        super().__init__("forbidden", "You are not allowed to do this.", 403)


class SessionNotFound(AuthError):
    def __init__(self) -> None:
        super().__init__("session_not_found", "That session does not exist.", 404)


class GoogleDisabled(AuthError):
    def __init__(self) -> None:
        super().__init__("google_disabled", "Sign in with Google is not available.", 404)


class GoogleTokenInvalid(AuthError):
    def __init__(self) -> None:
        super().__init__("google_token_invalid", "We could not check your Google sign in.", 401)
