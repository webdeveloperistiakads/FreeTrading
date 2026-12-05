"""The private admin address, the office allow-list and the Access and security screen.

Phase: admin 3

The address is two random names kept in the database (one row, admin_access):

  admin_path  where the pages and the sign-in endpoints are. The owner can change it.
  api_prefix  where the signed in staff's API is. It stays when the path changes, so that the
              sessions (and their cookie) carry on. Without a session it answers like nothing.

Neither is ever written to the audit log or to a log line.
"""

import logging
import uuid
from datetime import timedelta

from app.core import admin_address, clock
from app.core.config import get_settings
from app.modules.admin.access_repository import AccessRepository
from app.modules.admin.access_schemas import (
    CHANGE_CONFIRMATION,
    AccessOut,
    AllowListEntryOut,
    AllowListOut,
    LockoutRules,
    SessionBounds,
    SignInAttemptOut,
)
from app.modules.admin.exceptions import (
    AddressNotAllowed,
    AllowListEntryNotFound,
    BadAddress,
    TooManyPathChanges,
    WouldLockYouOut,
    WrongPathConfirmation,
)
from app.modules.admin.models import AdminAccess, AdminAllowlistEntry, StaffSession
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.admin.staff_auth_service import LOCK_AFTER, LOCK_FOR, StaffAuthService
from app.modules.users.service import UsersService

logger = logging.getLogger("freya.admin_access")

PATH_CHANGED = "admin.path_changed"
PATH_REVEALED = "admin.path_revealed"
PATH_RESET = "admin.path_reset_console"  # not counted against the owner's three a day
LIST_ON = "admin.allowlist_on"
LIST_OFF = "admin.allowlist_off"
LIST_ADDED = "admin.allowlist_added"
LIST_REMOVED = "admin.allowlist_removed"
CHANGES_A_DAY = 3
MOST_ENTRIES = 50
ATTEMPTS_SHOWN = 20
CONSOLE = "server console"
WARNING = (
    "While the allow-list is on, the admin opens only from these addresses. Home and mobile "
    "internet addresses often change: if yours does, you are locked out until somebody with "
    "access to the server turns the list off."
)


def site_base() -> str:
    """Where the website is, as the owner types it."""
    settings = get_settings()
    local = settings.ENV == "development"
    return (settings.FRONTEND_URL if local else settings.SITE_URL).rstrip("/")


def _is_development() -> bool:
    return get_settings().ENV == "development"


class AccessService:
    def __init__(
        self,
        repo: AccessRepository,
        audit: AdminService,
        users: UsersService,
        sign_in: StaffAuthService,
    ) -> None:
        self.repo = repo
        self.audit = audit
        self.users = users
        self.sign_in = sign_in

    # ------------------------------------------------------------------ the address
    async def row(self, *, lock: bool = False) -> AdminAccess:
        """The one row. A fresh install gets it here, from ADMIN_PATH_DEFAULT."""
        found = await self.repo.access_row(lock=lock)
        if found is None:
            start = get_settings().ADMIN_PATH_DEFAULT.strip().strip("/")
            if not start:
                start = (
                    admin_address.DEVELOPMENT_PATH
                    if _is_development()
                    else admin_address.new_path()
                )
            await self.repo.create_access_row(start[:64], admin_address.new_path())
            found = await self.repo.access_row(lock=lock)
        assert found is not None  # noqa: S101  (just made)
        return found

    @staticmethod
    def open_for_business(row: AdminAccess) -> bool:
        """Outside development a guessable address keeps the whole admin shut."""
        development = _is_development()
        return admin_address.usable(
            row.admin_path, development=development
        ) and admin_address.usable(row.api_prefix, development=development)

    @staticmethod
    def link(row: AdminAccess) -> str:
        return f"{site_base()}/{row.admin_path}"

    async def check_at_start(self) -> bool:
        ready = self.open_for_business(await self.row())
        if not ready:
            logger.error(
                "THE ADMIN PANEL IS SHUT: its address is guessable. Run: "
                "python -m scripts.show_admin_path --reset"
            )
        return ready

    @staticmethod
    def cookie_paths(row: AdminAccess) -> tuple[str, str]:
        """Where the staff cookies go, as the browser sees it."""
        return f"/{row.admin_path}", f"/{row.api_prefix}"

    async def admits(self, row: AdminAccess, address: str | None) -> bool:
        """May this internet address reach the admin at all?"""
        if not row.allowlist_enabled:
            return True
        # in front of a live site there is always a proxy: without TRUSTED_PROXY_COUNT every
        # visitor would look like our own web server, so nobody is let in
        if not _is_development() and get_settings().TRUSTED_PROXY_COUNT == 0:
            return False
        return admin_address.covers([e.cidr for e in await self.repo.allowlist()], address)

    @staticmethod
    def notice_for(row: AdminAccess, session: StaffSession) -> bool:
        """Was the link changed by somebody else's doing since this session began?"""
        return (
            row.changed_at is not None
            and row.changed_at >= session.created_at
            and row.changed_session_id != session.id
        )

    async def _record(
        self,
        actor: Staff | None,
        action: str,
        *,
        reason: str | None = None,
        before: dict[str, object] | None = None,
        after: dict[str, object] | None = None,
    ) -> None:
        await self.audit.record_audit(
            action=action,
            entity_type="settings",
            entity_id="admin_access",
            actor_user_id=actor.user_id if actor else None,
            actor_role=actor.role if actor else "console",
            actor_name=None if actor else CONSOLE,
            reason=reason,
            before=before,
            after=after,
            ip=actor.ip if actor else None,
        )

    async def reveal(self, actor: Staff) -> str:
        row = await self.row()
        await self._record(actor, PATH_REVEALED)
        return self.link(row)

    async def _changes_left(self) -> int:
        used = await self.repo.count_actions(PATH_CHANGED, clock.utcnow() - timedelta(days=1))
        return max(0, CHANGES_A_DAY - used)

    async def change_path(
        self, actor: Staff, session_id: uuid.UUID, reason: str, confirm: str
    ) -> tuple[AdminAccess, str]:
        if confirm.strip() != CHANGE_CONFIRMATION:
            raise WrongPathConfirmation(CHANGE_CONFIRMATION)
        # the lock makes two changes at once count as two
        row = await self.row(lock=True)
        if await self._changes_left() == 0:
            raise TooManyPathChanges(CHANGES_A_DAY)
        row.admin_path = admin_address.new_path()
        row.changed_at = clock.utcnow()
        row.changed_by = actor.user_id
        row.changed_session_id = session_id
        await self.repo.flush()
        await self._record(actor, PATH_CHANGED, reason=reason)
        return row, self.link(row)

    async def reset_from_console(self) -> str:
        """For somebody with the server: new names for both, whatever state they were in."""
        row = await self.row(lock=True)
        row.admin_path = admin_address.new_path()
        row.api_prefix = admin_address.new_path()
        row.changed_at = clock.utcnow()
        row.changed_by = None
        row.changed_session_id = None
        await self.repo.flush()
        await self._record(None, PATH_RESET, reason="Reset with the server console command")
        return self.link(row)

    # ------------------------------------------------------------------ the allow-list
    async def allow_list(self, your_address: str | None) -> AllowListOut:
        row = await self.row()
        return AllowListOut(
            enabled=row.allowlist_enabled,
            entries=[
                AllowListEntryOut(
                    id=e.id,
                    address=e.cidr,
                    label=e.label,
                    added_at=e.created_at,
                    covers_you=admin_address.covers([e.cidr], your_address),
                )
                for e in await self.repo.allowlist()
            ],
            your_address=your_address,
            warning=WARNING,
        )

    @staticmethod
    def _keeps_you_in(entries: list[str], address: str | None) -> None:
        if not _is_development() and get_settings().TRUSTED_PROXY_COUNT == 0:
            raise AddressNotAllowed(
                "The server does not know visitors' real addresses yet: TRUSTED_PROXY_COUNT "
                "must be set first."
            )
        if not admin_address.covers(entries, address):
            raise WouldLockYouOut(address)

    async def switch(self, actor: Staff, enabled: bool, reason: str) -> AllowListOut:
        row = await self.row(lock=True)
        if enabled:
            self._keeps_you_in([e.cidr for e in await self.repo.allowlist()], actor.ip)
        before = row.allowlist_enabled
        row.allowlist_enabled = enabled
        await self.repo.flush()
        await self._record(
            actor,
            LIST_ON if enabled else LIST_OFF,
            reason=reason,
            before={"enabled": before},
            after={"enabled": enabled},
        )
        return await self.allow_list(actor.ip)

    async def add_entry(self, actor: Staff, typed: str, label: str, reason: str) -> AllowListOut:
        try:
            network = admin_address.parse_entry(typed)
        except ValueError as exc:
            raise BadAddress(str(exc)) from exc
        await self.row(lock=True)  # one change of the list at a time
        entries = await self.repo.allowlist()
        value = str(network)
        if any(e.cidr == value for e in entries):
            raise BadAddress("That entry is on the list already.")
        if len(entries) >= MOST_ENTRIES:
            raise BadAddress(f"The list holds at most {MOST_ENTRIES} entries.")
        self._keeps_you_in([*(e.cidr for e in entries), value], actor.ip)
        await self.repo.add(AdminAllowlistEntry(cidr=value, label=label, created_by=actor.user_id))
        # "range", not "address": an office range is not a person's address and stays readable
        await self._record(actor, LIST_ADDED, reason=reason, after={"range": value, "label": label})
        return await self.allow_list(actor.ip)

    async def remove_entry(self, actor: Staff, entry_id: uuid.UUID, reason: str) -> AllowListOut:
        await self.row(lock=True)
        entries = await self.repo.allowlist()
        found = next((e for e in entries if e.id == entry_id), None)
        if found is None:
            raise AllowListEntryNotFound
        rest = [e.cidr for e in entries if e.id != entry_id]
        if admin_address.covers([found.cidr], actor.ip) and not admin_address.covers(
            rest, actor.ip
        ):
            raise WouldLockYouOut(actor.ip)
        found.deleted_at = clock.utcnow()
        found.deleted_by = actor.user_id
        await self.repo.flush()
        await self._record(actor, LIST_REMOVED, reason=reason, before={"range": found.cidr})
        return await self.allow_list(actor.ip)

    async def turn_off_from_console(self) -> bool:
        """True if it was on."""
        row = await self.row(lock=True)
        was = row.allowlist_enabled
        row.allowlist_enabled = False
        await self.repo.flush()
        if was:
            await self._record(
                None,
                LIST_OFF,
                reason="Turned off with the server console command",
                before={"enabled": True},
                after={"enabled": False},
            )
        return was

    # ------------------------------------------------------------------ the screen
    async def overview(self, actor: Staff) -> AccessOut:
        row = await self.row()
        changed_by = None
        if row.changed_at:
            names = await self.users.names([row.changed_by]) if row.changed_by else {}
            changed_by = names.get(row.changed_by, "") if row.changed_by else CONSOLE
        attempts = await self.repo.recent_attempts(ATTEMPTS_SHOWN)
        people = await self.users.by_ids(list({a.user_id for a in attempts if a.user_id}))
        accounts = {key: user.email or user.name for key, user in people.items()}
        minutes = int(LOCK_FOR.total_seconds() // 60)
        return AccessOut(
            link_masked=f"{site_base()}/{'•' * 8}",
            link_changed_at=row.changed_at,
            link_changed_by=changed_by,
            link_changes_left_today=await self._changes_left(),
            lockout=LockoutRules(
                failed_tries=LOCK_AFTER,
                locked_minutes=minutes,
                text=f"After {LOCK_AFTER} wrong tries in a row the account is locked for "
                f"{minutes} minutes.",
            ),
            sessions=await self.sign_in.session_settings(),
            session_bounds=SessionBounds(
                idle_minutes_min=10,
                idle_minutes_max=120,
                absolute_hours_min=1,
                absolute_hours_max=24,
            ),
            allow_list=await self.allow_list(actor.ip),
            active_sessions=len(await self.repo.open_sessions(clock.utcnow())),
            recent_sign_ins=[
                SignInAttemptOut(
                    at=a.created_at,
                    account=accounts.get(a.user_id, "Unknown account")
                    if a.user_id
                    else "Unknown account",
                    step=a.step,
                    result=a.result,
                    ip_area=a.ip_area,
                    device=a.device,
                )
                for a in attempts
            ],
        )
