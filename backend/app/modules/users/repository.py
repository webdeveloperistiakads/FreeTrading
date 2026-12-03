"""All database queries for users.

Phase: 2
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Text, cast, delete, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import Address, User, UserRole


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ---- users
    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return (
            await self.session.execute(
                select(User).where(User.id == user_id, User.deleted_at.is_(None))
            )
        ).scalar_one_or_none()

    async def get_by_phone(self, phone: str) -> User | None:
        return (
            await self.session.execute(
                select(User).where(User.phone == phone, User.deleted_at.is_(None))
            )
        ).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        return (
            await self.session.execute(
                select(User).where(User.email == email, User.deleted_at.is_(None))
            )
        ).scalar_one_or_none()

    async def get_by_google_sub(self, sub: str) -> User | None:
        return (
            await self.session.execute(
                select(User).where(User.google_sub == sub, User.deleted_at.is_(None))
            )
        ).scalar_one_or_none()

    async def add_user(self, user: User, roles: list[str]) -> User:
        """Insert the user and roles. Raises IntegrityError on a duplicate phone or email."""
        user.roles = [UserRole(role=role) for role in roles]
        self.session.add(user)
        await self.flush()
        return user

    async def end_read(self) -> None:
        """End a transaction that only read, which gives its connection back to the pool. Rows
        already loaded stay usable, and the next query starts a new transaction."""
        await self.session.commit()

    async def flush(self) -> None:
        """Write pending changes. A savepoint keeps a duplicate error from poisoning the request."""
        async with self.session.begin_nested():
            await self.session.flush()

    # ---- addresses
    async def list_addresses(self, user_id: uuid.UUID) -> list[Address]:
        result = await self.session.execute(
            select(Address)
            .where(Address.user_id == user_id, Address.deleted_at.is_(None))
            .order_by(Address.is_default.desc(), Address.created_at.desc())
        )
        return list(result.scalars())

    async def get_address(self, user_id: uuid.UUID, address_id: uuid.UUID) -> Address | None:
        return (
            await self.session.execute(
                select(Address).where(
                    Address.id == address_id,
                    Address.user_id == user_id,
                    Address.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()

    async def add_address(self, address: Address) -> Address:
        self.session.add(address)
        await self.session.flush()
        return address

    async def clear_default(self, user_id: uuid.UUID, except_id: uuid.UUID | None = None) -> None:
        query = update(Address).where(
            Address.user_id == user_id, Address.is_default.is_(True), Address.deleted_at.is_(None)
        )
        if except_id is not None:
            query = query.where(Address.id != except_id)
        await self.session.execute(query.values(is_default=False))

    async def soft_delete_address(self, address: Address) -> None:
        address.deleted_at = datetime.now(UTC)
        address.is_default = False
        await self.session.flush()

    # ---- roles
    async def add_role(self, user_id: uuid.UUID, role: str) -> None:
        await self.session.execute(
            insert(UserRole).values(user_id=user_id, role=role).on_conflict_do_nothing()
        )
        await self._reload_roles(user_id)

    async def remove_role(self, user_id: uuid.UUID, role: str) -> None:
        await self.session.execute(
            delete(UserRole).where(UserRole.user_id == user_id, UserRole.role == role)
        )
        await self._reload_roles(user_id)

    async def _reload_roles(self, user_id: uuid.UUID) -> None:
        user = await self.session.get(User, user_id)
        if user is not None:
            await self.session.refresh(user, ["roles"])

    async def ids_with_role(self, role: str) -> list[uuid.UUID]:
        result = await self.session.execute(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .where(UserRole.role == role, User.deleted_at.is_(None))
        )
        return list(result.scalars())

    # ------------------------------------------------------------------ staff
    async def by_ids(self, ids: list[uuid.UUID]) -> list[User]:
        return list((await self.session.execute(select(User).where(User.id.in_(ids)))).scalars())

    async def matching_ids(self, ids: list[uuid.UUID], text: str) -> list[uuid.UUID]:
        """Those of these accounts whose name, email or phone holds the text."""
        digits = "".join(c for c in text if c not in " -()+")
        found = [
            User.name.icontains(text, autoescape=True),
            cast(User.email, Text).icontains(text, autoescape=True),
        ]
        if digits.isdigit() and len(digits) >= 4:
            found.append(User.phone.contains(digits[-10:], autoescape=True))
        query = select(User.id).where(User.id.in_(ids), or_(*found))
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ admin
    async def search(
        self,
        text: str | None,
        phone: str | None,
        role: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[User]:
        query = select(User).where(User.deleted_at.is_(None))
        wanted = []
        if text:
            like = f"%{text}%"
            # as text: that is what the trigram index is on (ILIKE ignores case anyway)
            wanted += [User.name.ilike(like), cast(User.email, Text).ilike(like)]
        if phone:
            wanted.append(User.phone.like(f"%{phone}%"))
        if wanted:
            query = query.where(or_(*wanted))
        if role:
            query = query.where(User.id.in_(select(UserRole.user_id).where(UserRole.role == role)))
        if after:
            query = query.where(tuple_(User.created_at, User.id) < tuple_(*after))
        query = query.order_by(User.created_at.desc(), User.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def names(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        if not ids:
            return {}
        query = select(User.id, User.name).where(User.id.in_(ids))
        return {i: n for i, n in (await self.session.execute(query)).all()}
