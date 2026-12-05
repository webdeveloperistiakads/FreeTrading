"""The team: the owner creates, changes, disables and deletes staff, and hands the ownership over.

Phase: admin 2

Every method here is for the owner alone (checked again inside, whatever the permission data says),
never acts on the owner's own account, and writes an audit row with the reason. The owner never
sees or sets anybody's password: a new account gets a one time invite link.
"""

import logging
import secrets
import uuid
from collections.abc import Mapping
from datetime import timedelta
from html import escape
from typing import Any

from app.core import clock, totp
from app.core.config import get_settings
from app.core.pagination import CursorPage, decode_cursor, encode_cursor
from app.core.permissions import Role
from app.core.phone import mask_phone
from app.core.security import hash_token
from app.core.staff_permissions import (
    KEYS,
    LEGACY_OF,
    NONE,
    STAFF_LEGACY,
    Level,
    StaffRole,
    effective_permissions,
    never_allowed,
)
from app.integrations.email import get_email_provider
from app.integrations.sms import get_sms_provider
from app.modules.admin.access_service import AccessService, site_base
from app.modules.admin.exceptions import (
    EmailNotConfigured,
    MemberNotFound,
    NotForThisRole,
    OwnerOnly,
    OwnerProtected,
    OwnerRoleRefused,
    SelfAction,
    UnknownPermission,
    UnknownRole,
    WrongConfirmation,
    WrongStaffCode,
    WrongStatus,
)
from app.modules.admin.models import StaffInvite, StaffMember, StaffOwnershipCode
from app.modules.admin.schemas import AuditLogOut, Staff
from app.modules.admin.service import AdminService
from app.modules.admin.staff_auth_service import INVITE_FOR, StaffAuthService
from app.modules.admin.staff_repository import StaffRepository
from app.modules.admin.staff_schemas import (
    InvitedOut,
    LastSignIn,
    NewStaffIn,
    StaffMemberDetail,
    StaffMemberOut,
)
from app.modules.auth.service import AuthService
from app.modules.users.exceptions import EmailTaken, PhoneTaken
from app.modules.users.service import UserAccount, UsersService

logger = logging.getLogger("freya.staff")

CONTACT_KEPT = timedelta(days=90)  # a deleted account's email and phone stay taken this long
CODE_FOR = timedelta(minutes=10)
CODE_TRIES = 5
LISTED = ("invited", "active", "disabled")
STAFF_ROLE_VALUES = [Role(r.value) for r in STAFF_LEGACY]


class TeamService:
    def __init__(
        self,
        repo: StaffRepository,
        audit: AdminService,
        users: UsersService,
        auth: AuthService,
        sign_in: StaffAuthService,
        access: AccessService,
    ) -> None:
        self.access = access
        self.repo = repo
        self.audit = audit
        self.users = users
        self.auth = auth
        self.sign_in = sign_in

    # ------------------------------------------------------------------ rules
    async def _require_owner(self, actor: Staff) -> StaffMember:
        row = await self.repo.staff_member(actor.user_id)
        if row is None or row.role != StaffRole.OWNER or row.status != "active":
            raise OwnerOnly
        return row

    async def _target(self, actor: Staff, staff_id: uuid.UUID) -> tuple[StaffMember, UserAccount]:
        """Somebody the owner may act on: not deleted, not themselves, never an owner."""
        await self._require_owner(actor)
        row = await self.repo.member(staff_id, lock=True)
        user = (await self.users.by_ids([row.user_id])).get(row.user_id) if row else None
        if row is None or user is None or row.status == "deleted":
            raise MemberNotFound
        if row.user_id == actor.user_id:
            raise SelfAction
        if row.role == StaffRole.OWNER:
            raise OwnerProtected
        return row, user

    @staticmethod
    def _confirm(typed: str, user: UserAccount) -> None:
        # an account made before invites may have no email: its phone number is typed instead
        expected = user.email or user.phone or ""
        if not expected or not StaffAuthService.same_text(typed, expected):
            raise WrongConfirmation

    @staticmethod
    def _role(value: str) -> StaffRole:
        if value == StaffRole.OWNER:
            raise OwnerRoleRefused
        try:
            return StaffRole(value)
        except ValueError as exc:
            raise UnknownRole from exc

    @staticmethod
    def _overrides(role: StaffRole, wanted: dict[str, str]) -> dict[str, str]:
        for key, level in wanted.items():
            if key not in KEYS or (level != NONE and level not in {x.word for x in Level}):
                raise UnknownPermission
            if level != NONE and never_allowed(role, key):
                raise NotForThisRole(key)
        return wanted

    async def _log(
        self,
        actor: Staff,
        action: str,
        user_id: uuid.UUID,
        reason: str,
        *,
        before: Mapping[str, Any] | None = None,
        after: Mapping[str, Any] | None = None,
    ) -> None:
        await self.audit.record_audit(
            action=action,
            entity_type="user",
            entity_id=str(user_id),
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            before=dict(before) if before else None,
            after={**(after or {}), "reason": reason},
            reason=reason,
            ip=actor.ip,
        )

    async def _end_everything(self, user_id: uuid.UUID, reason: str) -> int:
        ended = await self.repo.revoke_sessions(clock.utcnow(), reason, user_id=user_id)
        return ended + await self.auth.logout_all(user_id)

    # ------------------------------------------------------------------ reading
    async def _rows(self, rows: list[StaffMember]) -> list[StaffMemberOut]:
        ids = {r.user_id for r in rows} | {r.created_by for r in rows if r.created_by}
        people = await self.users.by_ids(list(ids))
        out = []
        for row in rows:
            user = people[row.user_id]
            maker = people.get(row.created_by) if row.created_by else None
            out.append(
                StaffMemberOut(
                    id=row.id,
                    user_id=row.user_id,
                    name=user.name,
                    email=user.email,
                    phone_masked=mask_phone(user.phone) if user.phone else None,
                    role=row.role,
                    status=row.status,
                    owner=row.role == StaffRole.OWNER,
                    two_factor=row.totp_confirmed_at is not None,
                    last_sign_in=LastSignIn(
                        at=row.last_sign_in_at,
                        device=row.last_sign_in_device,
                        ip_area=row.last_sign_in_area,
                    )
                    if row.last_sign_in_at
                    else None,
                    created_by=maker.name if maker else None,
                    created_at=row.created_at,
                )
            )
        return out

    async def team(
        self,
        actor: Staff,
        *,
        role: str | None,
        status: str | None,
        search: str | None,
        cursor: str | None,
        limit: int,
    ) -> CursorPage[StaffMemberOut]:
        await self._require_owner(actor)
        statuses = (status,) if status in LISTED else LISTED
        user_ids = None
        if search and search.strip():
            everybody = await self.repo.members(statuses=statuses, role=role)
            user_ids = await self.users.matching_ids([r.user_id for r in everybody], search)
        after = None
        if cursor:
            last_id, created = decode_cursor(cursor)
            after = (created, uuid.UUID(last_id))
        rows = await self.repo.members(
            role=role, statuses=statuses, user_ids=user_ids, after=after, limit=limit + 1
        )
        page = rows[:limit]
        return CursorPage(
            items=await self._rows(page),
            next_cursor=encode_cursor(str(page[-1].id), page[-1].created_at)
            if len(rows) > limit
            else None,
        )

    async def member(
        self, actor: Staff, staff_id: uuid.UUID, current_session: uuid.UUID
    ) -> StaffMemberDetail:
        await self._require_owner(actor)
        row = await self.repo.member(staff_id)
        if row is None or row.status == "deleted":
            raise MemberNotFound
        overrides = await self.repo.overrides(row.id)
        permissions = (
            effective_permissions(StaffRole(row.role), overrides) if row.status == "active" else {}
        )
        base = (await self._rows([row]))[0]
        return StaffMemberDetail(
            **base.model_dump(),
            permissions={key: level.word for key, level in permissions.items()},
            overrides=overrides,
            sessions=await self.sign_in.sessions(current_session, row.user_id),
            activity=[
                AuditLogOut.model_validate(r, from_attributes=True)
                for r in await self.repo.activity(row.user_id, 20)
            ],
        )

    # ------------------------------------------------------------------ creating and inviting
    async def _free_contact(self, email: str, phone: str) -> None:
        """An email or phone is taken while any account has it. A staff account deleted more
        than 90 days ago gives both back."""
        for found, error in (
            (await self.users.get_by_email(email), EmailTaken),
            (await self.users.get_by_phone(phone), PhoneTaken),
        ):
            if found is None:
                continue
            row = await self.repo.staff_member(found.id)
            if (
                row is None
                or row.status != "deleted"
                or row.deleted_at is None
                or row.deleted_at > clock.utcnow() - CONTACT_KEPT
            ):
                raise error
            await self._release(row, found)

    async def _release(self, row: StaffMember, user: UserAccount) -> None:
        await self.users.release_contact(user)
        row.released_at = clock.utcnow()
        await self.repo.flush()

    async def release_old_contacts(self) -> int:
        rows = await self.repo.deleted_before(clock.utcnow() - CONTACT_KEPT)
        people = await self.users.by_ids([r.user_id for r in rows])
        for row in rows:
            await self._release(row, people[row.user_id])
        return len(rows)

    async def _invite(self, actor: Staff, row: StaffMember, user: UserAccount) -> str | None:
        """A new link, which kills every older one. Sent by email; also returned to the owner on
        a development machine."""
        settings = get_settings()
        development = settings.ENV == "development"
        if settings.ENV == "production" and settings.EMAIL_PROVIDER == "fake":
            raise EmailNotConfigured
        now = clock.utcnow()
        await self.repo.revoke_invites(row.id, now)
        token = secrets.token_urlsafe(32)
        await self.repo.add(
            StaffInvite(
                staff_id=row.id,
                token_hash=hash_token(token),
                created_by=actor.user_id,
                expires_at=now + INVITE_FOR,
            )
        )
        # at the private address. The token comes after the #: the browser never sends it to a
        # server, so it is in no access log. (The real page is not designed yet; development
        # has the temporary one.)
        private = (await self.access.row()).admin_path
        link = (
            f"{site_base()}/{private}/gate/staff/invite/page#token={token}"
            if development
            else f"{site_base()}/{private}#invite={token}"
        )
        text = (
            f"Hello {user.name},\n\nYou have been invited to the Freya Trading staff area. "
            f"Open this link within 24 hours to set your password and two-factor:\n{link}\n"
        )
        await get_email_provider().send(
            user.email or "",
            "Your Freya Trading staff invite",
            f"<p>{escape(text).replace(chr(10), '<br>')}</p>",
            text,
        )
        return link if development else None

    async def create(self, actor: Staff, data: NewStaffIn) -> InvitedOut:
        await self._require_owner(actor)
        role = self._role(data.role)
        overrides = self._overrides(role, data.overrides)
        email = data.email.strip().lower()
        await self._free_contact(email, data.phone)
        user = await self.users.create_user(
            name=data.name, phone=data.phone, email=email, roles=[Role(LEGACY_OF[role].value)]
        )
        row = await self.repo.add_staff_member(
            StaffMember(
                user_id=user.id, role=role.value, status="invited", created_by=actor.user_id
            )
        )
        for key, level in overrides.items():
            await self.repo.set_override(row.id, key, level, actor.user_id)
        link = await self._invite(actor, row, user)
        await self.audit.record_audit(
            action="staff.invite",
            entity_type="user",
            entity_id=str(user.id),
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            after={"name": user.name, "role": row.role, "status": "invited",
                   "permissions": overrides},
            ip=actor.ip,
        )  # fmt: skip
        return InvitedOut(member=(await self._rows([row]))[0], invite_link=link)

    async def resend(self, actor: Staff, staff_id: uuid.UUID, reason: str) -> InvitedOut:
        row, user = await self._target(actor, staff_id)
        if row.status != "invited":
            raise WrongStatus("Only somebody who has not finished the invite can get a new one.")
        row.failed_attempts, row.locked_until = 0, None
        link = await self._invite(actor, row, user)
        await self._log(actor, "staff.invite_resent", user.id, reason)
        return InvitedOut(member=(await self._rows([row]))[0], invite_link=link)

    # ------------------------------------------------------------------ the owner's actions
    async def disable(
        self, actor: Staff, staff_id: uuid.UUID, reason: str, confirm: str
    ) -> StaffMemberOut:
        row, user = await self._target(actor, staff_id)
        self._confirm(confirm, user)
        if row.status == "disabled":
            raise WrongStatus("This account is disabled already.")
        before = row.status
        row.status = "disabled"
        row.disabled_at = clock.utcnow()
        row.disabled_by = actor.user_id
        row.disabled_reason = reason
        await self.repo.revoke_invites(row.id, clock.utcnow())
        ended = await self._end_everything(user.id, "disabled")
        await self.repo.flush()
        await self._log(
            actor, "staff.disable", user.id, reason,
            before={"status": before}, after={"status": "disabled", "sessions_ended": ended},
        )  # fmt: skip
        return (await self._rows([row]))[0]

    async def enable(self, actor: Staff, staff_id: uuid.UUID, reason: str) -> StaffMemberOut:
        row, user = await self._target(actor, staff_id)
        if row.status != "disabled":
            raise WrongStatus("This account is not disabled.")
        # somebody who never finished the invite needs a new one
        row.status = "active" if user.password_hash else "invited"
        row.disabled_at = row.disabled_by = row.disabled_reason = None
        row.failed_attempts, row.locked_until = 0, None
        if user.status != "active":
            await self.users.set_blocked(user, False)
        await self.repo.flush()
        await self._log(
            actor, "staff.enable", user.id, reason,
            before={"status": "disabled"}, after={"status": row.status},
        )  # fmt: skip
        return (await self._rows([row]))[0]

    async def delete(self, actor: Staff, staff_id: uuid.UUID, reason: str, confirm: str) -> None:
        """The account stays in the database (the audit history names it) but can never sign in
        again; its email and phone stay taken for 90 days."""
        row, user = await self._target(actor, staff_id)
        self._confirm(confirm, user)
        before = row.status
        now = clock.utcnow()
        row.status = "deleted"
        row.deleted_at = now
        row.totp_secret_enc = None
        row.totp_confirmed_at = None
        row.must_set_up_2fa = True
        await self.repo.replace_recovery_codes(row.id, [])
        await self.repo.clear_overrides(row.id)
        await self.repo.revoke_invites(row.id, now)
        await self.users.set_blocked(user, True)
        ended = await self._end_everything(user.id, "deleted")
        await self._log(
            actor, "staff.delete", user.id, reason,
            before={"status": before, "role": row.role},
            after={"status": "deleted", "sessions_ended": ended},
        )  # fmt: skip

    async def reset_two_factor(
        self, actor: Staff, staff_id: uuid.UUID, reason: str
    ) -> StaffMemberOut:
        row, user = await self._target(actor, staff_id)
        had = row.totp_confirmed_at is not None
        row.totp_secret_enc = None
        row.totp_confirmed_at = None
        row.totp_last_step = None
        row.must_set_up_2fa = True
        row.failed_attempts, row.locked_until = 0, None
        await self.repo.replace_recovery_codes(row.id, [])
        ended = await self._end_everything(user.id, "two_factor_reset")
        await self.repo.flush()
        await self._log(
            actor, "staff.two_factor_reset", user.id, reason,
            before={"two_factor": had}, after={"two_factor": False, "sessions_ended": ended},
        )  # fmt: skip
        return (await self._rows([row]))[0]

    async def sign_out(self, actor: Staff, staff_id: uuid.UUID, reason: str) -> int:
        _, user = await self._target(actor, staff_id)
        ended = await self._end_everything(user.id, "forced")
        await self._log(actor, "staff.force_sign_out", user.id, reason, after={"ended": ended})
        return ended

    async def change_role(
        self,
        actor: Staff,
        staff_id: uuid.UUID,
        role_value: str,
        wanted: dict[str, str],
        reason: str,
    ) -> StaffMemberOut:
        """The role and the person's own extras and removals, which replace the old ones. Their
        sessions end: new rights start with a new sign in."""
        row, user = await self._target(actor, staff_id)
        role = self._role(role_value)
        overrides = self._overrides(role, wanted)
        before = {"role": row.role, "permissions": await self.repo.overrides(row.id)}
        row.role = role.value
        await self.users.replace_roles(user, Role(LEGACY_OF[role].value), STAFF_ROLE_VALUES)
        await self.repo.clear_overrides(row.id)
        for key, level in overrides.items():
            await self.repo.set_override(row.id, key, level, actor.user_id)
        ended = await self._end_everything(user.id, "role_changed")
        await self.repo.flush()
        await self._log(
            actor, "staff.role", user.id, reason, before=before,
            after={"role": role.value, "permissions": overrides, "sessions_ended": ended},
        )  # fmt: skip
        return (await self._rows([row]))[0]

    # ------------------------------------------------------------------ handing over
    async def transfer_start(self, actor: Staff, session_id: uuid.UUID, reason: str) -> None:
        """A six digit code for the owner, good for 10 minutes in this session."""
        owner = await self._require_owner(actor)
        user = (await self.users.by_ids([actor.user_id]))[actor.user_id]
        code = f"{secrets.randbelow(1_000_000):06d}"
        await self.repo.drop_ownership_codes(owner.id)
        await self.repo.add(
            StaffOwnershipCode(
                staff_id=owner.id,
                session_id=session_id,
                code_hash=totp.keyed_hash("ownership", code),
                expires_at=clock.utcnow() + CODE_FOR,
            )
        )
        await self._log(actor, "staff.ownership_code", actor.user_id, reason)
        text = f"Freya Trading: your ownership transfer code is {code}. It ends in 10 minutes."
        if get_settings().ENV == "development":
            # only on a developer's machine; the log never holds it anywhere else
            logger.warning("DEVELOPMENT ONLY ownership transfer code: %s", code)
        if user.phone:
            await get_sms_provider().send(user.phone, text)
        else:
            await get_email_provider().send(user.email or "", "Ownership transfer", text, text)

    async def transfer(
        self, actor: Staff, session_id: uuid.UUID, email: str, code: str, reason: str
    ) -> StaffMemberOut:
        """The person with that work email becomes the owner, the old owner a co-admin. Both are
        signed out everywhere."""
        owner = await self._require_owner(actor)
        asked = await self.repo.ownership_code(owner.id)
        if (
            asked is None
            or asked.session_id != session_id
            or asked.expires_at <= clock.utcnow()
            or asked.attempts >= CODE_TRIES
        ):
            raise WrongStatus("Ask for a new code first.")
        if not secrets.compare_digest(asked.code_hash, totp.keyed_hash("ownership", code.strip())):
            asked.attempts += 1
            await self.repo.commit()  # counted although the request fails
            raise WrongStaffCode
        found = await self.users.get_by_email(email)
        row = await self.repo.staff_member(found.id) if found else None
        if found is None or row is None:
            raise MemberNotFound
        if row.user_id == actor.user_id:
            raise SelfAction
        if row.status != "active" or row.totp_confirmed_at is None:
            raise WrongStatus("The new owner must be active and have two-factor set up.")
        asked.used_at = clock.utcnow()
        before = row.role
        owner_user = (await self.users.by_ids([actor.user_id]))[actor.user_id]
        # the old owner steps down first: there is never a moment with two
        owner.role = StaffRole.CO_ADMIN.value
        await self.repo.clear_overrides(owner.id)
        await self.repo.flush()
        row.role = StaffRole.OWNER.value
        await self.repo.clear_overrides(row.id)
        await self.users.replace_roles(found, Role.ADMIN, STAFF_ROLE_VALUES)
        await self.users.replace_roles(owner_user, Role.ADMIN, STAFF_ROLE_VALUES)
        await self.repo.flush()
        await self._log(
            actor, "staff.ownership_received", found.id, reason,
            before={"role": before}, after={"role": StaffRole.OWNER.value},
        )  # fmt: skip
        await self._log(
            actor, "staff.ownership_given", actor.user_id, reason,
            before={"role": StaffRole.OWNER.value}, after={"role": StaffRole.CO_ADMIN.value},
        )  # fmt: skip
        await self._end_everything(found.id, "ownership")
        await self._end_everything(actor.user_id, "ownership")
        return (await self._rows([row]))[0]
