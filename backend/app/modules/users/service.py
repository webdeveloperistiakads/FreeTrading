"""Business rules for users; the only place other modules may call.

Phase: 2
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError

from app.core.permissions import Role
from app.core.phone import normalize_phone
from app.core.security import hash_password_async, verify_password_async
from app.modules.locations.service import LocationsService
from app.modules.users.exceptions import (
    AddressNotFound,
    EmailTaken,
    InvalidLocation,
    NoAccount,
    PhoneTaken,
    TooManyAddresses,
    WrongCurrentPassword,
)
from app.modules.users.models import Address, User
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import (
    AddressIn,
    AddressOut,
    AddressUpdateIn,
    DeliveryZone,
    MeOut,
    ThemePref,
)

MAX_ADDRESSES = 10

# The account other modules may hold (auth reads its fields). Import this name, never the model.
UserAccount = User


class UsersService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: UsersRepository, locations: LocationsService) -> None:
        self.repo = repo
        self.locations = locations

    # ------------------------------------------------------------------ accounts
    async def get_user(self, user_id: uuid.UUID) -> User | None:
        return await self.repo.get_by_id(user_id)

    async def require_user(self, user_id: uuid.UUID) -> User:
        user = await self.repo.get_by_id(user_id)
        if user is None:
            raise NoAccount
        return user

    async def get_by_phone(self, phone: str) -> User | None:
        return await self.repo.get_by_phone(phone)

    async def get_by_email(self, email: str) -> User | None:
        return await self.repo.get_by_email(email.strip().lower())

    async def get_by_google_sub(self, sub: str) -> User | None:
        return await self.repo.get_by_google_sub(sub)

    async def find_by_identifier(self, identifier: str) -> User | None:
        """A phone number (01712345678, +8801712345678) or an email address."""
        text = identifier.strip()
        if "@" in text:
            return await self.get_by_email(text)
        phone = normalize_phone(text)
        return await self.repo.get_by_phone(phone) if phone else None

    async def ensure_free(self, phone: str | None, email: str | None) -> None:
        """Raise PhoneTaken or EmailTaken when either already belongs to an account."""
        if phone and await self.repo.get_by_phone(phone):
            raise PhoneTaken
        if email and await self.repo.get_by_email(email.strip().lower()):
            raise EmailTaken

    async def create_user(
        self,
        *,
        name: str,
        phone: str | None,
        email: str | None = None,
        password: str | None = None,
        password_hash: str | None = None,
        marketing_sms: bool = False,
        phone_verified: bool = False,
        google_sub: str | None = None,
        roles: list[Role] | None = None,
    ) -> User:
        """Create an account. Raises PhoneTaken or EmailTaken when either is already used.

        A request passes `password_hash`, made while it held no database connection. A script
        may pass `password` instead."""
        email = email.strip().lower() if email else None
        await self.ensure_free(phone, email)
        if password and password_hash is None:
            password_hash = await hash_password_async(password)
        user = User(
            name=name,
            phone=phone,
            email=email,
            password_hash=password_hash,
            marketing_sms=marketing_sms,
            phone_verified_at=datetime.now(UTC) if phone_verified else None,
            google_sub=google_sub,
        )
        try:
            return await self.repo.add_user(user, [str(r) for r in roles or [Role.CUSTOMER]])
        except IntegrityError as exc:  # two sign ups at the same moment
            raise (EmailTaken() if "email" in str(exc.orig) else PhoneTaken()) from exc

    async def add_role(self, user_id: uuid.UUID, role: Role) -> None:
        await self.repo.add_role(user_id, str(role))

    async def remove_role(self, user_id: uuid.UUID, role: Role) -> None:
        await self.repo.remove_role(user_id, str(role))

    async def ids_with_role(self, role: Role) -> list[uuid.UUID]:
        return await self.repo.ids_with_role(str(role))

    async def names(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        return await self.repo.names(ids)

    # ---- staff accounts (app/modules/admin/team_service.py)
    async def by_ids(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, User]:
        return {user.id: user for user in await self.repo.by_ids(ids)}

    async def matching_ids(self, ids: list[uuid.UUID], text: str) -> list[uuid.UUID]:
        return await self.repo.matching_ids(ids, text.strip())

    async def replace_roles(self, user: User, give: Role, taken: list[Role]) -> None:
        """Take every role of `taken` away and give one."""
        for role in taken:
            if role != give:
                await self.repo.remove_role(user.id, str(role))
        await self.repo.add_role(user.id, str(give))

    async def set_blocked(self, user: User, blocked: bool) -> None:
        user.status = "blocked" if blocked else "active"
        await self.repo.flush()

    async def release_contact(self, user: User) -> None:
        """Give the phone number and email of a long deleted account free. The name stays."""
        user.phone = user.email = user.google_sub = None
        user.phone_verified_at = None
        await self.repo.flush()

    async def record_login(self, user: User) -> None:
        user.last_login_at = datetime.now(UTC)
        await self.repo.flush()

    async def mark_phone_verified(self, user: User) -> None:
        if user.phone_verified_at is None:
            user.phone_verified_at = datetime.now(UTC)
            await self.repo.flush()

    async def link_google(self, user: User, sub: str) -> None:
        user.google_sub = sub
        await self.repo.flush()

    async def set_password(self, user: User, new_password: str) -> None:
        """Call before writing anything else: the transaction ends here, so that no database
        connection is held while the password is hashed."""
        await self.repo.end_read()
        user.password_hash = await hash_password_async(new_password)
        if user.phone and user.phone_verified_at is None:
            user.phone_verified_at = datetime.now(UTC)
        await self.repo.flush()

    async def change_password(
        self, user: User, current_password: str | None, new_password: str
    ) -> None:
        """People who already have a password must give the current one. Call before writing
        anything else (see set_password)."""
        if user.password_hash:
            await self.repo.end_read()
            if not (
                current_password
                and await verify_password_async(current_password, user.password_hash)
            ):
                raise WrongCurrentPassword
        await self.set_password(user, new_password)

    @staticmethod
    def me_out(user: User) -> MeOut:
        return MeOut(
            id=user.id,
            name=user.name,
            phone=user.phone,
            email=user.email,
            phone_verified=user.phone_verified_at is not None,
            marketing_sms=user.marketing_sms,
            theme_pref=user.theme_pref,
            roles=user.role_names,
            has_password=user.password_hash is not None,
            created_at=user.created_at,
        )

    async def update_me(
        self,
        user: User,
        *,
        name: str | None = None,
        email: str | None = None,
        marketing_sms: bool | None = None,
    ) -> User:
        if name is not None:
            user.name = name
        if marketing_sms is not None:
            user.marketing_sms = marketing_sms
        if email is not None and email.lower() != (user.email or "").lower():
            if await self.repo.get_by_email(email.lower()):
                raise EmailTaken
            user.email = email.lower()
        try:
            await self.repo.flush()
        except IntegrityError as exc:
            raise EmailTaken from exc
        return user

    async def set_theme(self, user: User, theme: ThemePref) -> User:
        user.theme_pref = theme
        await self.repo.flush()
        return user

    # ------------------------------------------------------------------ addresses
    async def _address_out(self, address: Address) -> AddressOut:
        inside = await self.locations.is_delivery_inside_dhaka(
            address.district_id, address.upazila_id, address.area
        )
        zone: DeliveryZone = "inside_dhaka" if inside else "outside_dhaka"
        return AddressOut(
            id=address.id,
            label=address.label,
            recipient_name=address.recipient_name,
            phone=address.phone,
            division_id=address.division_id,
            district_id=address.district_id,
            upazila_id=address.upazila_id,
            area=address.area,
            address_line=address.address_line,
            is_default=address.is_default,
            delivery_zone=zone,
        )

    async def list_addresses(self, user_id: uuid.UUID) -> list[AddressOut]:
        return [await self._address_out(a) for a in await self.repo.list_addresses(user_id)]

    async def get_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> AddressOut:
        address = await self.repo.get_address(user_id, address_id)
        if address is None:
            raise AddressNotFound(address_id)
        return await self._address_out(address)

    async def add_address(self, user_id: uuid.UUID, data: AddressIn) -> AddressOut:
        existing = await self.repo.list_addresses(user_id)
        if len(existing) >= MAX_ADDRESSES:
            raise TooManyAddresses(MAX_ADDRESSES)
        if not await self.locations.location_chain_is_valid(
            data.division_id, data.district_id, data.upazila_id
        ):
            raise InvalidLocation
        make_default = data.is_default or not existing  # the first address is the default
        if make_default:
            await self.repo.clear_default(user_id)
        address = await self.repo.add_address(
            Address(
                user_id=user_id,
                **data.model_dump(exclude={"is_default"}),
                is_default=make_default,
            )
        )
        return await self._address_out(address)

    async def update_address(
        self, user_id: uuid.UUID, address_id: uuid.UUID, data: AddressUpdateIn
    ) -> AddressOut:
        address = await self.repo.get_address(user_id, address_id)
        if address is None:
            raise AddressNotFound(address_id)
        for key, value in data.model_dump(exclude_unset=True).items():
            if value is not None or key == "upazila_id":  # upazila may be cleared
                setattr(address, key, value)
        if not await self.locations.location_chain_is_valid(
            address.division_id, address.district_id, address.upazila_id
        ):
            raise InvalidLocation
        await self.repo.flush()
        return await self._address_out(address)

    async def set_default_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> AddressOut:
        address = await self.repo.get_address(user_id, address_id)
        if address is None:
            raise AddressNotFound(address_id)
        await self.repo.clear_default(user_id, except_id=address.id)
        address.is_default = True
        await self.repo.flush()
        return await self._address_out(address)

    async def delete_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> None:
        address = await self.repo.get_address(user_id, address_id)
        if address is None:
            raise AddressNotFound(address_id)
        was_default = address.is_default
        await self.repo.soft_delete_address(address)
        if was_default:  # hand the default to the newest address that is left
            remaining = await self.repo.list_addresses(user_id)
            if remaining:
                remaining[0].is_default = True
                await self.repo.flush()
