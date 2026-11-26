"""All database queries for cart.

Phase: 4
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cart.models import Cart, CartItem


class CartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_cart(self, user_id: uuid.UUID) -> Cart | None:
        return (
            await self.session.execute(select(Cart).where(Cart.user_id == user_id))
        ).scalar_one_or_none()

    async def lock_cart(self, user_id: uuid.UUID) -> Cart:
        """The person's cart (made if missing), locked until the transaction ends, so two
        requests from the same person run one after the other."""
        await self.session.execute(
            insert(Cart)
            .values(id=uuid.uuid4(), user_id=user_id)
            .on_conflict_do_nothing(index_elements=[Cart.user_id])
        )
        return (
            await self.session.execute(
                select(Cart).where(Cart.user_id == user_id).with_for_update()
            )
        ).scalar_one()

    async def items(self, cart_id: uuid.UUID) -> list[CartItem]:
        result = await self.session.execute(
            select(CartItem)
            .where(CartItem.cart_id == cart_id)
            .order_by(CartItem.created_at, CartItem.id)
            .execution_options(populate_existing=True)
        )
        return list(result.scalars())

    async def add_item(self, item: CartItem) -> None:
        self.session.add(item)
        await self.session.flush()

    async def delete_items(self, cart_id: uuid.UUID, item_ids: list[uuid.UUID] | None) -> int:
        """Delete these items of this cart (None = all). Returns how many went."""
        query = delete(CartItem).where(CartItem.cart_id == cart_id)
        if item_ids is not None:
            query = query.where(CartItem.id.in_(item_ids))
        result = await self.session.execute(query)
        return int(result.rowcount or 0)  # type: ignore[attr-defined]

    async def touch(self, cart: Cart) -> None:
        await self.session.execute(
            update(Cart).where(Cart.id == cart.id).values(updated_at=datetime.now(UTC))
        )
        await self.session.flush()

    async def empty_untouched(self, before: datetime) -> int:
        """Empty carts not changed since `before`. Returns how many items were removed."""
        stale = select(Cart.id).where(Cart.updated_at < before)
        result = await self.session.execute(delete(CartItem).where(CartItem.cart_id.in_(stale)))
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
