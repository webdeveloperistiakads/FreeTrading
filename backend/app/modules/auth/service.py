"""Business rules for auth; the only place other modules may call.

Phase: 2

Login by code, login by password, sign up, refresh with rotation, logout, password reset and
Google sign in. Slow work (sending the SMS) is queued after the database commit through
core/events.py, never inside the request.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from redis.exceptions import RedisError

from app.core import events, metrics
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Role
from app.core.phone import normalize_phone
from app.core.rate_limit import limit
from app.core.redis import get_redis
from app.core.security import (
    TokenError,
    TokenExpired,
    create_access_token,
    create_signup_token,
    decode_token,
    hash_password_async,
    hash_token,
    new_csrf_token,
    new_opaque_token,
    verify_password_async,
)
from app.integrations.google import GoogleVerifier
from app.integrations.google.base import InvalidGoogleToken
from app.modules.admin.staff_service import StaffService
from app.modules.auth.exceptions import (
    GoogleDisabled,
    GoogleTokenInvalid,
    InvalidSignupToken,
    NoPassword,
    NotLoggedIn,
    SessionEnded,
    SessionNotFound,
    TokenExpiredError,
    TooManyTries,
    WrongCode,
    WrongPassword,
)
from app.modules.auth.models import UserSession
from app.modules.auth.otp import OTP_TTL_SECONDS, OtpStore
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import OtpPurpose, SessionOut
from app.modules.users.exceptions import AccountBlocked, NoAccount, PhoneTaken
from app.modules.users.schemas import CurrentUser
from app.modules.users.service import UserAccount, UsersService

OTP_EVENT = "auth.otp_requested"
OTP_RESEND_SECONDS = 60
OTP_PER_PHONE_HOUR = 5
# many customers share one mobile network address, so this is not set lower
OTP_PER_IP_HOUR = 20
REFRESH_GRACE_SECONDS = 10  # a second tab refreshing at the same moment is not an attack
SHORT_SESSION_DAYS = 1  # "remember me" off: the cookie ends with the browser, the row after a day


class RefreshFailure(StrEnum):
    INVALID = "invalid"  # unknown, expired or logged out: log in again
    REUSED = "reused"  # an old token came back: every session of that person was ended
    RACE = "race"  # lost a race with another tab that just refreshed: keep the new cookies
    BLOCKED = "blocked"


@dataclass
class IssuedSession:
    user: UserAccount
    session_id: uuid.UUID
    access_token: str
    refresh_token: str
    csrf_token: str
    remember_me: bool


@dataclass
class VerifyResult:
    session: IssuedSession | None = None
    signup_token: str | None = None


@dataclass
class RefreshResult:
    session: IssuedSession | None = None
    failure: RefreshFailure | None = None


def _trim(value: str | None, size: int) -> str | None:
    return value[:size] if value else None


def _count_refusal(reason: str) -> None:
    metrics.count(metrics.FAILED_LOGINS, reason=reason)


def _login_key(identifier: str) -> str:
    text = identifier.strip().lower()
    return text if "@" in text else (normalize_phone(text) or text)


class AuthService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: AuthRepository, users: UsersService, staff: StaffService) -> None:
        self.staff = staff
        self.repo = repo
        self.users = users
        self.otp = OtpStore()

    # ------------------------------------------------------------------ sessions
    async def _start_session(
        self,
        user: UserAccount,
        *,
        remember_me: bool,
        user_agent: str | None,
        ip: str | None,
        created_at: datetime | None = None,
        real_login: bool = True,
    ) -> IssuedSession:
        now = datetime.now(UTC)
        refresh_token = new_opaque_token()
        days = get_settings().REFRESH_TOKEN_DAYS if remember_me else SHORT_SESSION_DAYS
        row = UserSession(
            user_id=user.id,
            refresh_token_hash=hash_token(refresh_token),
            user_agent=_trim(user_agent, 255),
            ip=_trim(ip, 45),
            remember_me=remember_me,
            last_used_at=now,
            expires_at=now + timedelta(days=days),
        )
        if created_at is not None:
            row.created_at = created_at  # a refresh keeps "logged in since"
        await self.repo.add_session(row)
        if real_login:
            await self.users.record_login(user)
            await self.staff.signed_in(
                user.id, user.name, user.role_names, ip=ip, user_agent=user_agent
            )
        return IssuedSession(
            user=user,
            session_id=row.id,
            access_token=create_access_token(str(user.id), {"sid": str(row.id)}),
            refresh_token=refresh_token,
            csrf_token=new_csrf_token(),
            remember_me=remember_me,
        )

    @staticmethod
    def _ensure_active(user: UserAccount) -> None:
        if user.status != "active":
            raise AccountBlocked

    async def authenticate_access(self, token: str) -> CurrentUser:
        """Turn the freya_access cookie into the person making the request."""
        try:
            claims = decode_token(token, "access")
            user_id = uuid.UUID(claims["sub"])
            session_id = uuid.UUID(claims["sid"])
        except TokenExpired as exc:
            raise TokenExpiredError from exc
        except (TokenError, KeyError, ValueError) as exc:
            raise NotLoggedIn from exc
        now = datetime.now(UTC)
        row = await self.repo.get_session(session_id)
        if (
            row is None
            or row.user_id != user_id
            or row.revoked_at is not None
            or row.expires_at <= now
        ):
            raise SessionEnded
        user = await self.users.get_user(user_id)
        if user is None:
            raise SessionEnded
        self._ensure_active(user)
        return CurrentUser(
            id=user.id,
            name=user.name,
            phone=user.phone,
            email=user.email,
            roles=frozenset(user.role_names),
            session_id=session_id,
        )

    # ------------------------------------------------------------------ one time codes
    async def request_otp(self, phone: str, purpose: OtpPurpose, ip: str) -> None:
        """Text a six digit code: 60 s between sends, 3 per 15 min and 5 per hour per phone,
        20 per hour per IP."""
        await limit(f"otp_gap:{phone}", 1, OTP_RESEND_SECONDS, fail_open=False)
        await limit(f"otp_phone:{phone}", 3, 15 * 60, fail_open=False)
        await limit(
            f"otp_phone_hour:{phone}",
            OTP_PER_PHONE_HOUR,
            60 * 60,
            fail_open=False,
            message="This number has asked for too many codes. Please try again in {wait}.",
        )
        await limit(
            f"otp_ip:{ip}",
            OTP_PER_IP_HOUR,
            60 * 60,
            fail_open=False,
            message="Too many codes were asked for from this connection. Please try again "
            "in {wait}.",
        )
        await self.otp.ensure_not_blocked(phone)
        user = await self.users.get_by_phone(phone)
        if purpose == "login":
            if user is None:
                raise NoAccount
            self._ensure_active(user)
        elif purpose == "signup":
            if user is not None:
                raise PhoneTaken
        elif user is None:
            return  # reset_password: never reveal whether a number has an account
        code = await self.otp.issue(purpose, phone)
        await events.publish(OTP_EVENT, {"phone": phone, "code": code, "purpose": purpose})

    async def verify_otp(
        self,
        phone: str,
        code: str,
        purpose: OtpPurpose,
        *,
        ip: str,
        user_agent: str | None,
        remember_me: bool = True,
    ) -> VerifyResult:
        await limit(f"otp_verify_ip:{ip}", 30, 15 * 60, fail_open=False)
        if purpose == "reset_password":
            # Only tells the site the code is right so it can ask for the new password.
            # The code is used up later, by /password/reset.
            await self.otp.check(purpose, phone, code, consume=False)
            return VerifyResult()
        try:
            await self.otp.check(purpose, phone, code)
        except (WrongCode, TooManyTries):
            if purpose == "login":
                _count_refusal("wrong_code")
            raise
        user = await self.users.get_by_phone(phone)
        if purpose == "signup":
            if user is not None:
                raise PhoneTaken
            return VerifyResult(signup_token=create_signup_token(phone))
        if user is None:
            raise NoAccount
        self._ensure_active(user)
        await self.users.mark_phone_verified(user)
        session = await self._start_session(
            user, remember_me=remember_me, user_agent=user_agent, ip=ip
        )
        return VerifyResult(session=session)

    # ------------------------------------------------------------------ sign up and log in
    async def signup(
        self,
        *,
        name: str,
        phone: str,
        email: str | None,
        password: str | None,
        marketing_sms: bool,
        signup_token: str,
        remember_me: bool,
        ip: str,
        user_agent: str | None,
    ) -> IssuedSession:
        try:
            claims = decode_token(signup_token, "signup")
        except TokenError as exc:  # includes expired
            raise InvalidSignupToken from exc
        if claims["sub"] != phone:
            raise InvalidSignupToken
        used_key = f"signup_used:{claims['jti']}"
        try:
            redis = get_redis(patient=True)
            if await redis.exists(used_key):
                raise InvalidSignupToken
        except RedisError as exc:
            raise AppError("service_unavailable", "Please try again in a moment.", 503) from exc
        await self.users.ensure_free(phone, email)  # refused before any hashing is paid for
        password_hash = None
        if password:
            # hashing is slow when many do it at once: no database connection is held meanwhile
            await self.repo.end_read()
            password_hash = await hash_password_async(password)
        user = await self.users.create_user(
            name=name,
            phone=phone,
            email=email,
            password_hash=password_hash,
            marketing_sms=marketing_sms,
            phone_verified=True,
            roles=[Role.CUSTOMER],
        )
        await redis.set(used_key, "1", ex=15 * 60)  # a phone check works for one sign up only
        return await self._start_session(
            user, remember_me=remember_me, user_agent=user_agent, ip=ip
        )

    async def login(
        self,
        identifier: str,
        password: str,
        *,
        remember_me: bool,
        ip: str,
        user_agent: str | None,
    ) -> IssuedSession:
        await limit(f"login_id:{_login_key(identifier)}", 5, 15 * 60, fail_open=False)
        await limit(f"login_ip:{ip}", 30, 15 * 60, fail_open=False)
        user = await self.users.find_by_identifier(identifier)
        if user is None:
            _count_refusal("no_account")
            raise NoAccount
        if user.password_hash is None:
            _count_refusal("no_password")
            raise NoPassword
        # Checking the password takes long when many log in at once: no database connection (and
        # no open transaction) is held meanwhile. Nothing has been written yet.
        await self.repo.end_read()
        if not await verify_password_async(password, user.password_hash):
            _count_refusal("wrong_password")
            if await self.staff.sign_event(
                "staff.sign_in_failed",
                user.id,
                user.name,
                user.role_names,
                ip=ip,
                user_agent=user_agent,
            ):
                await self.repo.commit()  # kept although the request now fails
            raise WrongPassword
        if user.status != "active":
            _count_refusal("blocked")
        self._ensure_active(user)
        return await self._start_session(
            user, remember_me=remember_me, user_agent=user_agent, ip=ip
        )

    # ------------------------------------------------------------------ refresh and log out
    async def refresh(
        self, refresh_token: str, *, ip: str | None, user_agent: str | None
    ) -> RefreshResult:
        """Swap the refresh token for a new one. An old token coming back ends every session."""
        now = datetime.now(UTC)
        row = await self.repo.get_session_by_hash(hash_token(refresh_token))
        if row is None:
            return RefreshResult(failure=RefreshFailure.INVALID)
        if row.revoked_at is not None:
            if row.revoke_reason != "rotated":
                return RefreshResult(failure=RefreshFailure.INVALID)
            if (now - row.revoked_at).total_seconds() <= REFRESH_GRACE_SECONDS:
                return RefreshResult(failure=RefreshFailure.RACE)
            await self.repo.revoke_all(row.user_id, "reuse_detected", now)
            return RefreshResult(failure=RefreshFailure.REUSED)
        if row.expires_at <= now:
            return RefreshResult(failure=RefreshFailure.INVALID)
        user = await self.users.get_user(row.user_id)
        if user is None:
            return RefreshResult(failure=RefreshFailure.INVALID)
        if user.status != "active":
            return RefreshResult(failure=RefreshFailure.BLOCKED)
        await self.repo.revoke(row, "rotated", now)
        session = await self._start_session(
            user,
            remember_me=row.remember_me,
            user_agent=user_agent or row.user_agent,
            ip=ip or row.ip,
            created_at=row.created_at,
            real_login=False,
        )
        return RefreshResult(session=session)

    async def logout(self, *, refresh_token: str | None, access_token: str | None) -> None:
        """End this device's session. Safe to call twice."""
        if not refresh_token and not access_token:
            raise NotLoggedIn
        row: UserSession | None = None
        if refresh_token:
            row = await self.repo.get_session_by_hash(hash_token(refresh_token))
        if row is None and access_token:
            try:
                row = await self.repo.get_session(
                    uuid.UUID(decode_token(access_token, "access")["sid"])
                )
            except (TokenError, KeyError, ValueError):
                row = None
        if row is not None:
            was_open = row.revoked_at is None
            await self.repo.revoke(row, "logout", datetime.now(UTC))
            user = await self.users.get_user(row.user_id) if was_open else None
            if user is not None:
                await self.staff.sign_event(
                    "staff.sign_out",
                    user.id,
                    user.name,
                    user.role_names,
                    ip=row.ip,
                    user_agent=row.user_agent,
                )

    async def logout_all(self, user_id: uuid.UUID) -> int:
        return await self.repo.revoke_all(user_id, "logout_all", datetime.now(UTC))

    async def revoke_other_sessions(
        self, user_id: uuid.UUID, keep_session_id: uuid.UUID | None, reason: str
    ) -> int:
        return await self.repo.revoke_all(
            user_id, reason, datetime.now(UTC), except_id=keep_session_id
        )

    async def list_sessions(
        self, user_id: uuid.UUID, current_session_id: uuid.UUID
    ) -> list[SessionOut]:
        rows = await self.repo.list_active(user_id, datetime.now(UTC))
        return [
            SessionOut(
                id=r.id,
                user_agent=r.user_agent,
                ip=r.ip,
                created_at=r.created_at,
                last_used_at=r.last_used_at,
                is_current=r.id == current_session_id,
            )
            for r in rows
        ]

    async def revoke_session(self, user_id: uuid.UUID, session_id: uuid.UUID) -> None:
        row = await self.repo.get_session(session_id)
        if row is None or row.user_id != user_id or row.revoked_at is not None:
            raise SessionNotFound
        await self.repo.revoke(row, "revoked_by_user", datetime.now(UTC))

    async def delete_stale_sessions(self) -> int:
        now = datetime.now(UTC)
        return await self.repo.delete_stale(now - timedelta(days=30), now - timedelta(days=7))

    # ------------------------------------------------------------------ forgot password
    async def forgot_password(self, phone: str, ip: str) -> None:
        await self.request_otp(phone, "reset_password", ip)

    async def reset_password(
        self,
        phone: str,
        code: str,
        new_password: str,
        *,
        ip: str,
        user_agent: str | None,
    ) -> IssuedSession:
        await limit(f"otp_verify_ip:{ip}", 30, 15 * 60, fail_open=False)
        await self.otp.check("reset_password", phone, code)
        user = await self.users.get_by_phone(phone)
        if user is None:
            raise NoAccount
        self._ensure_active(user)
        await self.users.set_password(user, new_password)
        await self.repo.revoke_all(user.id, "password_reset", datetime.now(UTC))
        return await self._start_session(user, remember_me=True, user_agent=user_agent, ip=ip)

    # ------------------------------------------------------------------ Google
    async def google_login(
        self, id_token: str, verifier: GoogleVerifier, *, ip: str, user_agent: str | None
    ) -> IssuedSession:
        """Link to an existing account only by a verified email; otherwise make a new account.

        A new Google account has no phone yet, so `phone_verified` is false until the person adds
        and verifies one (checkout asks for it).
        """
        if not get_settings().GOOGLE_ENABLED:
            raise GoogleDisabled
        try:
            identity = await verifier.verify(id_token)
        except InvalidGoogleToken as exc:
            raise GoogleTokenInvalid from exc
        user = await self.users.get_by_google_sub(identity.sub)
        verified_email = identity.email if identity.email and identity.email_verified else None
        if user is None and verified_email:
            user = await self.users.get_by_email(verified_email)
            if user is not None:
                await self.users.link_google(user, identity.sub)
        if user is None:
            taken = verified_email and await self.users.get_by_email(verified_email)
            name = (identity.name or (verified_email or "Freya customer").split("@")[0]).strip()
            user = await self.users.create_user(
                name=name[:60] or "Freya customer",
                phone=None,
                email=None if taken else verified_email,
                google_sub=identity.sub,
                roles=[Role.CUSTOMER],
            )
        self._ensure_active(user)
        return await self._start_session(user, remember_me=True, user_agent=user_agent, ip=ip)


OTP_EXPIRES_IN_SECONDS = OTP_TTL_SECONDS
