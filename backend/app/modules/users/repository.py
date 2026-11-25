"""All database queries for users.

Phase: 2
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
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
