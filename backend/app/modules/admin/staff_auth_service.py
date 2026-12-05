"""Staff sign in: password, then the authenticator app. Server side sessions, lockout, step-up and
invites.

Phase: admin 2

A member of staff signs in only here; the customers' sign in refuses staff accounts. The cookie
holds a random token, the database only its hash, and every request looks the session up, so ending
one is instant.

  password  right password, waiting for the code (10 minutes)
  enrol     right password but no authenticator app yet: may only set one up
  full      signed in: ends after the idle time, and after the absolute time whatever happens

Five wrong tries in a row (password, code, recovery code or step-up) lock the account for 15
minutes. An unknown, locked, disabled, deleted or only invited account is answered exactly like a
wrong password, after the same slow password check.
"""

import hmac
import uuid
from datetime import datetime, timedelta

from app.core import clock, totp
from app.core.audit_context import area_of, device_of, hash_ip
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.password_rules import password_problem
from app.core.qr import svg_data_uri
from app.core.rate_limit import limit
from app.core.security import (
    hash_password_async,
    hash_token,
    new_opaque_token,
    verify_password_async,
)
from app.modules.admin.exceptions import (
    InviteInvalid,
    MemberNotFound,
    SetupRequired,
    SignInFailed,
    StaffSessionNotFound,
    StepUpRequired,
    WeakPassword,
    WrongStaffCode,
)
from app.modules.admin.models import (
    StaffInvite,
    StaffMember,
    StaffSession,
    StaffSettings,
    StaffSignInAttempt,
)
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.admin.staff_repository import StaffRepository
from app.modules.admin.staff_schemas import (
    EnrolOut,
    InviteAcceptOut,
    SessionRow,
    SessionSettings,
    SessionSettingsIn,
)
from app.modules.admin.staff_service import StaffService, staff_roles_of
from app.modules.auth.exceptions import NotLoggedIn
from app.modules.users.schemas import CurrentUser
from app.modules.users.service import UserAccount, UsersService

StaffSessionRow = StaffSession  # for app/api/deps.py, which reads it

IDLE_MINUTES = 30
ABSOLUTE_HOURS = 12
PENDING_MINUTES = 10  # time to type the code, or to set the app up
MAX_SESSIONS = 5
LOCK_AFTER = 5
LOCK_FOR = timedelta(minutes=15)
STEP_UP_FOR = timedelta(minutes=10)
TOUCH_EVERY = timedelta(seconds=30)
INVITE_FOR = timedelta(hours=24)
KEEP_ATTEMPTS = timedelta(days=180)
KEEP_ENDED_SESSIONS = timedelta(days=30)
# tries in 15 minutes, over every step together
PER_ADDRESS = 40
PER_ACCOUNT = 15
WINDOW = 15 * 60


_made: list[str] = []


async def _nobody() -> str:
    """A password hash that matches nothing: unknown accounts cost the same time as known ones."""
    if not _made:
        _made.append(await hash_password_async(new_opaque_token()))
    return _made[0]


class Client:
    """Where a request comes from."""

    def __init__(self, ip: str | None, user_agent: str | None) -> None:
        self.ip = ip
        self.user_agent = user_agent

    @property
    def trace(self) -> dict[str, str | None]:
        return {
            "ip_hash": hash_ip(self.ip) if self.ip else None,
            "ip_area": area_of(self.ip) if self.ip else None,
            "device": device_of(self.user_agent),
        }


class StaffAuthService:
    def __init__(
        self,
        repo: StaffRepository,
        staff: StaffService,
        audit: AdminService,
        users: UsersService,
    ) -> None:
        self.repo = repo
        self.staff = staff
        self.audit = audit
        self.users = users

    # ------------------------------------------------------------------ attempts and lockout
    async def _record(
        self, step: str, result: str, user_id: uuid.UUID | None, client: Client
    ) -> None:
        await self.repo.add(
            StaffSignInAttempt(user_id=user_id, step=step, result=result, **client.trace)
        )

    async def _limits(
        self, step: str, account: str, user_id: uuid.UUID | None, client: Client
    ) -> None:
        try:
            address = hash_ip(client.ip or "unknown")
            await limit(f"staff_ip:{address}", PER_ADDRESS, WINDOW, fail_open=False)
            await limit(
                f"staff_account:{hash_token(account)}", PER_ACCOUNT, WINDOW, fail_open=False
            )
        except AppError as exc:
            if exc.status_code == 429:
                await self._record(step, "rate_limited", user_id, client)
                await self.repo.commit()
            raise

    @staticmethod
    def _locked(row: StaffMember) -> bool:
        return row.locked_until is not None and row.locked_until > clock.utcnow()

    async def _wrong(
        self, step: str, row: StaffMember, user: UserAccount | CurrentUser, client: Client
    ) -> bool:
        """Count one wrong try; True if this one locked the account. Kept although the request
        then fails."""
        locked = await self.repo.count_failure(row.id) >= LOCK_AFTER
        if locked:
            row.failed_attempts = 0
            row.locked_until = clock.utcnow() + LOCK_FOR
            await self.repo.revoke_sessions(
                clock.utcnow(), "locked", user_id=row.user_id, kinds=("password", "enrol")
            )
        await self._record(step, "locked" if locked else "wrong", row.user_id, client)
        await self.audit.record_audit(
            action="staff.locked" if locked else "staff.sign_in_failed",
            entity_type="user",
            entity_id=str(row.user_id),
            actor_user_id=row.user_id,
            actor_name=user.name,
            actor_role="staff",
            after={"step": step},
            ip=client.ip,
            user_agent=client.user_agent,
        )
        await self.repo.commit()
        return locked

    # ------------------------------------------------------------------ sessions
    async def session_settings(self) -> SessionSettings:
        row = await self.repo.settings_row()
        if row is None:
            return SessionSettings(idle_minutes=IDLE_MINUTES, absolute_hours=ABSOLUTE_HOURS)
        return SessionSettings(idle_minutes=row.idle_minutes, absolute_hours=row.absolute_hours)

    async def change_session_settings(
        self, actor: Staff, data: SessionSettingsIn
    ) -> SessionSettings:
        """Takes effect at each person's next sign in."""
        before = await self.session_settings()
        row = await self.repo.settings_row()
        if row is None:
            row = await self.repo.add(
                StaffSettings(idle_minutes=data.idle_minutes, absolute_hours=data.absolute_hours)
            )
        row.idle_minutes, row.absolute_hours = data.idle_minutes, data.absolute_hours
        row.updated_by = actor.user_id
        await self.repo.flush()
        after = await self.session_settings()
        await self.audit.record_audit(
            action="staff.session_settings",
            entity_type="settings",
            entity_id="sessions",
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            before=before.model_dump(),
            after={**after.model_dump(), "reason": data.reason},
            reason=data.reason,
            ip=actor.ip,
        )
        return after

    async def _new_session(
        self, user_id: uuid.UUID, kind: str, client: Client
    ) -> tuple[StaffSession, str]:
        """Always a new token. A sixth full session ends the oldest."""
        now = clock.utcnow()
        if kind == "full":
            chosen = await self.session_settings()
            idle, lasts = chosen.idle_minutes, timedelta(hours=chosen.absolute_hours)
            open_now = await self.repo.open_sessions(now, user_id)
            for row in open_now[: max(0, len(open_now) - MAX_SESSIONS + 1)]:
                await self.repo.revoke_sessions(now, "too_many", session_id=row.id)
        else:
            idle, lasts = PENDING_MINUTES, timedelta(minutes=PENDING_MINUTES)
            await self.repo.revoke_sessions(
                now, "replaced", user_id=user_id, kinds=("password", "enrol")
            )
        token = new_opaque_token()
        row = await self.repo.add(
            StaffSession(
                user_id=user_id,
                token_hash=hash_token(token),
                kind=kind,
                created_at=now,
                last_seen_at=now,
                expires_at=now + lasts,
                idle_minutes=idle,
                **client.trace,
            )
        )
        return row, token

    async def resolve(self, token: str | None) -> tuple[StaffSession, CurrentUser]:
        """The session behind a cookie, checked on every request; 401 for anything else."""
        row = await self.repo.session_by_hash(hash_token(token)) if token else None
        now = clock.utcnow()
        if (
            row is None
            or row.revoked_at is not None
            or row.expires_at <= now
            or row.last_seen_at + timedelta(minutes=row.idle_minutes) <= now
        ):
            raise NotLoggedIn
        user = await self.users.get_user(row.user_id)
        member = await self.repo.staff_member(row.user_id)
        if (
            user is None
            or user.status != "active"
            or user.deleted_at is not None
            or not staff_roles_of(user.role_names)
            or member is None
            or member.status != "active"
        ):
            raise NotLoggedIn
        if now - row.last_seen_at >= TOUCH_EVERY:
            row.last_seen_at = now
            await self.repo.flush()
        return row, CurrentUser(
            id=user.id,
            name=user.name,
            phone=user.phone,
            email=user.email,
            roles=frozenset(user.role_names),
            session_id=row.id,
        )

    # ------------------------------------------------------------------ password, then the code
    async def sign_in(self, identifier: str, password: str, client: Client) -> tuple[str, str]:
        """(the next step, the token of the half signed in session)."""
        user = await self.users.find_by_identifier(identifier)
        user_id = user.id if user else None
        account = str(user_id) if user_id else identifier.strip().lower()
        await self._limits("password", account, user_id, client)
        derived = staff_roles_of(user.role_names) if user else []
        member = await self.repo.staff_member(user.id) if user and derived else None
        if user is None or not derived:
            refused = "unknown"
        elif (
            user.status != "active"
            or user.deleted_at is not None
            or user.password_hash is None
            or (member is not None and member.status != "active")
        ):
            refused = "not_allowed"
        elif member is not None and self._locked(member):
            refused = "locked"
        else:
            refused = ""
        stored = user.password_hash if user and not refused else None
        await self.repo.end_read()
        right = await verify_password_async(password, stored or await _nobody())
        if refused or user is None:
            await self._record("password", refused or "unknown", user_id, client)
            await self.repo.commit()
            raise SignInFailed
        member = await self.staff.member_row(user.id, derived[0])
        if not right:
            await self._wrong("password", member, user, client)
            raise SignInFailed
        await self._record("password", "ok", user.id, client)
        kind = "password" if member.totp_confirmed_at else "enrol"
        _, token = await self._new_session(user.id, kind, client)
        return ("code" if kind == "password" else "enrol"), token

    async def _member_of(self, session: StaffSession) -> StaffMember:
        member = await self.repo.staff_member(session.user_id)
        if member is None:
            raise NotLoggedIn
        return member

    async def _second_factor(
        self, member: StaffMember, code: str | None, recovery_code: str | None
    ) -> bool:
        now = clock.utcnow()
        if code and member.totp_secret_enc and member.totp_confirmed_at:
            step = totp.matching_step(
                totp.decrypt_secret(member.totp_secret_enc), code, now, member.totp_last_step
            )
            return step is not None and await self.repo.use_step(member.id, step)
        if recovery_code and not code:
            return await self.repo.use_recovery_code(
                member.id, totp.recovery_hash(recovery_code), now
            )
        return False

    async def _full(self, user: UserAccount, member: StaffMember, client: Client) -> str:
        member.failed_attempts = 0
        member.locked_until = None
        await self.repo.flush()
        _, token = await self._new_session(user.id, "full", client)
        await self.users.record_login(user)
        await self.staff.signed_in(
            user.id, user.name, user.role_names, ip=client.ip, user_agent=client.user_agent
        )
        return token

    async def _user(self, user_id: uuid.UUID) -> UserAccount:
        user = await self.users.get_user(user_id)
        if user is None:
            raise NotLoggedIn
        return user

    async def second_step(
        self, session: StaffSession, code: str | None, recovery_code: str | None, client: Client
    ) -> str:
        """The code or a recovery code after the password. Returns the new full session."""
        if session.kind != "password":
            raise NotLoggedIn
        step = "recovery" if recovery_code and not code else "code"
        await self._limits(step, str(session.user_id), session.user_id, client)
        member = await self._member_of(session)
        user = await self._user(session.user_id)
        if self._locked(member):
            await self._record(step, "locked", user.id, client)
            await self.repo.commit()
            raise SignInFailed
        if not await self._second_factor(member, code, recovery_code):
            if await self._wrong(step, member, user, client):
                raise SignInFailed
            raise WrongStaffCode
        await self._record(step, "ok", user.id, client)
        await self.repo.revoke_sessions(clock.utcnow(), "completed", session_id=session.id)
        return await self._full(user, member, client)

    # ------------------------------------------------------------------ setting up the app
    def _setup(self, member: StaffMember, account: str) -> EnrolOut:
        """A fresh secret, shown now and never again."""
        secret = totp.new_secret()
        member.totp_secret_enc = totp.encrypt_secret(secret)
        member.totp_confirmed_at = None
        member.totp_last_step = None
        uri = totp.otpauth_uri(secret, account)
        return EnrolOut(secret=secret, otpauth_uri=uri, qr_image=svg_data_uri(uri))

    async def _confirm(self, member: StaffMember, code: str) -> list[str] | None:
        """The first code proves the app was set up. Returns the recovery codes, or None."""
        if member.totp_secret_enc is None or member.totp_confirmed_at is not None:
            return None
        now = clock.utcnow()
        step = totp.matching_step(totp.decrypt_secret(member.totp_secret_enc), code, now, None)
        if step is None:
            return None
        member.totp_confirmed_at = now
        member.totp_last_step = step
        member.must_set_up_2fa = False
        codes = totp.new_recovery_codes()
        await self.repo.replace_recovery_codes(member.id, [totp.recovery_hash(c) for c in codes])
        return codes

    async def enrol_start(self, session: StaffSession) -> EnrolOut:
        if session.kind != "enrol":
            raise NotLoggedIn
        member = await self._member_of(session)
        user = await self._user(session.user_id)
        setup = self._setup(member, user.email or user.name)
        await self.repo.flush()
        return setup

    async def enrol_confirm(
        self, session: StaffSession, code: str, client: Client
    ) -> tuple[str, list[str]]:
        if session.kind != "enrol":
            raise NotLoggedIn
        await self._limits("code", str(session.user_id), session.user_id, client)
        member = await self._member_of(session)
        user = await self._user(session.user_id)
        codes = await self._confirm(member, code)
        if codes is None:
            if await self._wrong("code", member, user, client):
                raise SignInFailed
            raise WrongStaffCode
        await self._record("code", "ok", user.id, client)
        await self.repo.revoke_sessions(clock.utcnow(), "completed", session_id=session.id)
        await self.audit.record_audit(
            action="staff.two_factor_on",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role="staff",
            ip=client.ip,
            user_agent=client.user_agent,
        )
        return await self._full(user, member, client), codes

    async def enrol_development(self, user_id: uuid.UUID) -> tuple[str, str, list[str]]:
        """For scripts.create_dev_admin: set the app up without a browser. Returns the secret,
        the otpauth address and the recovery codes. Never outside development."""
        if get_settings().ENV != "development":
            raise RuntimeError("only on a development machine")
        member = await self._member_of_user(user_id)
        user = await self._user(user_id)
        setup = self._setup(member, user.email or user.name)
        member.totp_confirmed_at = clock.utcnow()
        member.must_set_up_2fa = False
        member.failed_attempts, member.locked_until = 0, None
        codes = totp.new_recovery_codes()
        await self.repo.replace_recovery_codes(member.id, [totp.recovery_hash(c) for c in codes])
        await self.repo.revoke_sessions(clock.utcnow(), "password_reset", user_id=user_id)
        await self.repo.flush()
        return setup.secret, setup.otpauth_uri, codes

    async def _member_of_user(self, user_id: uuid.UUID) -> StaffMember:
        member = await self.repo.staff_member(user_id)
        if member is None:
            raise MemberNotFound
        return member

    # ------------------------------------------------------------------ step-up
    @staticmethod
    def require_step_up(session: StaffSession) -> None:
        if session.kind != "full":
            raise SetupRequired
        if session.stepped_up_at is None or session.stepped_up_at + STEP_UP_FOR <= clock.utcnow():
            raise StepUpRequired

    async def step_up(
        self, session: StaffSession, code: str, client: Client
    ) -> tuple[str, datetime]:
        """A fresh code proves it is still them: good for 10 minutes, with a new token."""
        await self._limits("step_up", str(session.user_id), session.user_id, client)
        member = await self._member_of(session)
        user = await self._user(session.user_id)
        if self._locked(member) or not await self._second_factor(member, code, None):
            if self._locked(member) or await self._wrong("step_up", member, user, client):
                await self.repo.revoke_sessions(clock.utcnow(), "locked", session_id=session.id)
                await self.repo.commit()
                raise SignInFailed
            raise WrongStaffCode
        now = clock.utcnow()
        token = new_opaque_token()
        session.token_hash = hash_token(token)
        session.stepped_up_at = now
        member.failed_attempts = 0
        await self.repo.flush()
        await self._record("step_up", "ok", user.id, client)
        await self.audit.record_audit(
            action="staff.step_up",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role="staff",
            ip=client.ip,
            user_agent=client.user_agent,
        )
        return token, now + STEP_UP_FOR

    # ------------------------------------------------------------------ signing out
    async def sign_out(self, token: str | None, client: Client) -> None:
        """Safe to call with an ended or unknown session."""
        row = await self.repo.session_by_hash(hash_token(token)) if token else None
        if row is None or row.revoked_at is not None:
            return
        await self.repo.revoke_sessions(clock.utcnow(), "logout", session_id=row.id)
        user = await self.users.get_user(row.user_id)
        if user is not None and row.kind == "full":
            await self.staff.sign_event(
                "staff.sign_out",
                user.id,
                user.name,
                user.role_names,
                ip=client.ip,
                user_agent=client.user_agent,
            )

    async def sessions(self, current: uuid.UUID, user_id: uuid.UUID | None) -> list[SessionRow]:
        """Open sessions of one person, or of everybody (user_id None), newest first."""
        rows = await self.repo.open_sessions(clock.utcnow(), user_id)
        names = await self.users.names(list({r.user_id for r in rows}))
        return [
            SessionRow(
                id=r.id,
                user_id=r.user_id,
                name=names.get(r.user_id, ""),
                device=r.device,
                ip_area=r.ip_area,
                signed_in_at=r.created_at,
                last_seen_at=r.last_seen_at,
                ends_at=r.expires_at,
                current=r.id == current,
            )
            for r in reversed(rows)
        ]

    async def _audit_ended(self, actor: Staff, target: uuid.UUID | None, count: int) -> None:
        await self.audit.record_audit(
            action="staff.sessions_ended",
            entity_type="user" if target else "staff",
            entity_id=str(target) if target else "everyone",
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            after={"ended": count},
            ip=actor.ip,
        )

    async def end_session(self, actor: Staff, session_id: uuid.UUID) -> None:
        """One's own, or anybody's for the owner. Somebody else's looks like no session."""
        row = await self.repo.staff_session(session_id)
        if (
            row is None
            or row.revoked_at is not None
            or row.kind != "full"
            or (row.user_id != actor.user_id and not await self.staff.is_owner(actor.user_id))
        ):
            raise StaffSessionNotFound
        await self.repo.revoke_sessions(clock.utcnow(), "ended", session_id=row.id)
        await self._audit_ended(actor, row.user_id, 1)

    async def user_of(self, staff_id: uuid.UUID) -> uuid.UUID:
        member = await self.repo.member(staff_id)
        if member is None:
            raise MemberNotFound
        return member.user_id

    async def end_all(self, actor: Staff, user_id: uuid.UUID | None) -> int:
        """Every session of one person (the actor included), or of everybody (None)."""
        count = await self.repo.revoke_sessions(
            clock.utcnow(), "ended", user_id=user_id, everyone=user_id is None
        )
        await self._audit_ended(actor, user_id, count)
        return count

    # ------------------------------------------------------------------ invites
    async def _invite(self, token: str) -> tuple[StaffInvite, StaffMember, UserAccount]:
        invite = await self.repo.invite_by_hash(hash_token(token))
        now = clock.utcnow()
        if (
            invite is None
            or invite.used_at is not None
            or invite.revoked_at is not None
            or invite.expires_at <= now
        ):
            raise InviteInvalid
        member = await self.repo.member(invite.staff_id)
        user = await self.users.get_user(member.user_id) if member else None
        if member is None or user is None or member.status != "invited" or self._locked(member):
            raise InviteInvalid
        return invite, member, user

    async def invite_valid(self, token: str, client: Client) -> bool:
        await self._limits("invite", hash_token(token), None, client)
        try:
            await self._invite(token)
        except InviteInvalid:
            return False
        return True

    async def accept_invite(
        self, token: str, password: str, code: str | None, client: Client
    ) -> tuple[InviteAcceptOut, str | None]:
        """Password first, which answers with the authenticator setup; then the same again with
        a code, which finishes the account and signs the person in. The invite works once."""
        await self._limits("invite", hash_token(token), None, client)
        invite, member, user = await self._invite(token)
        problem = password_problem(password, name=user.name, email=user.email)
        if problem:
            raise WeakPassword(problem)
        old_hash = user.password_hash
        await self.repo.end_read()
        if old_hash and await verify_password_async(password, old_hash):
            raise WeakPassword("Choose a password you have not used for this account before.")
        new_hash = await hash_password_async(password) if code else None
        invite, member, user = await self._invite(token)
        if code is None or new_hash is None:
            setup = self._setup(member, user.email or user.name)
            await self.repo.flush()
            return InviteAcceptOut(complete=False, setup=setup), None
        now = clock.utcnow()
        codes = await self._confirm(member, code)
        if codes is None:
            if await self._wrong("invite", member, user, client):
                raise InviteInvalid
            raise WrongStaffCode
        if not await self.repo.claim_invite(invite.id, now):
            raise InviteInvalid
        user.password_hash = new_hash
        member.status = "active"
        await self.repo.flush()
        await self._record("invite", "ok", user.id, client)
        await self.audit.record_audit(
            action="staff.invite_accepted",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=user.id,
            actor_name=user.name,
            actor_role="staff",
            before={"status": "invited"},
            after={"status": "active"},
            ip=client.ip,
            user_agent=client.user_agent,
        )
        full = await self._full(user, member, client)
        return InviteAcceptOut(complete=True, recovery_codes=codes), full

    # ------------------------------------------------------------------ housekeeping
    async def clean_up(self) -> int:
        now = clock.utcnow()
        return await self.repo.delete_old(now - KEEP_ENDED_SESSIONS, now - KEEP_ATTEMPTS)

    @staticmethod
    def same_text(typed: str, stored: str) -> bool:
        return hmac.compare_digest(typed.strip().casefold().encode(), stored.casefold().encode())
