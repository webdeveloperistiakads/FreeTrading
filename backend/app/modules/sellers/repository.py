"""All database queries for sellers.

Phase: 3, 5

Everything that belongs to a shop is read with its seller_id inside the query.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sellers.models import (
    Seller,
    SellerKyc,
    SellerMember,
    SellerPayoutAccount,
    SellerPlan,
    SellerSubscription,
)


class SellersRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, seller_id: uuid.UUID, *, lock: bool = False) -> Seller | None:
        query = select(Seller).where(Seller.id == seller_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def get_many(self, ids: list[uuid.UUID]) -> list[Seller]:
        if not ids:
            return []
        return list(
            (await self.session.execute(select(Seller).where(Seller.id.in_(ids)))).scalars()
        )

    async def get_by_slug(self, slug: str) -> Seller | None:
        return (
            await self.session.execute(select(Seller).where(Seller.slug == slug))
        ).scalar_one_or_none()

    async def active_page(self, after: tuple[str, uuid.UUID] | None, limit: int) -> list[Seller]:
        """Open shops by name; `after` is the (name, id) of the last row already given."""
        query = select(Seller).where(Seller.is_active.is_(True))
        if after is not None:
            query = query.where(tuple_(Seller.name, Seller.id) > tuple_(*after))
        query = query.order_by(Seller.name, Seller.id).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def inactive_ids(self) -> list[uuid.UUID]:
        result = await self.session.execute(select(Seller.id).where(Seller.is_active.is_(False)))
        return list(result.scalars())

    async def upsert(self, slug: str, values: dict[str, object]) -> Seller:
        row = await self.get_by_slug(slug)
        if row is None:
            row = Seller(slug=slug, name=str(values["name"]), status="active")
            self.session.add(row)
        for key, value in values.items():
            setattr(row, key, value)
        await self.session.flush()
        return row

    async def add(
        self,
        row: Seller
        | SellerMember
        | SellerKyc
        | SellerPayoutAccount
        | SellerPlan
        | SellerSubscription,
    ) -> None:
        self.session.add(row)
        await self.session.flush()

    async def flush(self) -> None:
        await self.session.flush()

    # ---- members
    async def membership(self, user_id: uuid.UUID) -> tuple[SellerMember, Seller] | None:
        row = (
            await self.session.execute(
                select(SellerMember, Seller)
                .join(Seller, Seller.id == SellerMember.seller_id)
                .where(SellerMember.user_id == user_id)
            )
        ).first()
        return None if row is None else (row[0], row[1])

    async def members(self, seller_id: uuid.UUID) -> list[SellerMember]:
        result = await self.session.execute(
            select(SellerMember)
            .where(SellerMember.seller_id == seller_id)
            # the owner first ("owner" sorts before "staff")
            .order_by(SellerMember.role, SellerMember.created_at, SellerMember.id)
        )
        return list(result.scalars())

    async def get_member(self, seller_id: uuid.UUID, member_id: uuid.UUID) -> SellerMember | None:
        return (
            await self.session.execute(
                select(SellerMember).where(
                    SellerMember.id == member_id, SellerMember.seller_id == seller_id
                )
            )
        ).scalar_one_or_none()

    async def delete_member(self, member: SellerMember) -> None:
        await self.session.delete(member)
        await self.session.flush()

    # ---- KYC
    async def kyc(self, seller_id: uuid.UUID) -> SellerKyc | None:
        return (
            await self.session.execute(select(SellerKyc).where(SellerKyc.seller_id == seller_id))
        ).scalar_one_or_none()

    # ---- payout accounts
    async def payout_accounts(self, seller_id: uuid.UUID) -> list[SellerPayoutAccount]:
        result = await self.session.execute(
            select(SellerPayoutAccount)
            .where(
                SellerPayoutAccount.seller_id == seller_id,
                SellerPayoutAccount.deleted_at.is_(None),
            )
            .order_by(SellerPayoutAccount.is_default.desc(), SellerPayoutAccount.created_at)
        )
        return list(result.scalars())

    async def payout_account(
        self, seller_id: uuid.UUID, account_id: uuid.UUID
    ) -> SellerPayoutAccount | None:
        return (
            await self.session.execute(
                select(SellerPayoutAccount).where(
                    SellerPayoutAccount.id == account_id,
                    SellerPayoutAccount.seller_id == seller_id,
                    SellerPayoutAccount.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()

    async def clear_default_payout(self, seller_id: uuid.UUID) -> None:
        await self.session.execute(
            update(SellerPayoutAccount)
            .where(
                SellerPayoutAccount.seller_id == seller_id,
                SellerPayoutAccount.is_default.is_(True),
            )
            .values(is_default=False)
        )

    async def soft_delete_payout(self, account: SellerPayoutAccount) -> None:
        account.deleted_at = datetime.now(UTC)
        account.is_default = False
        await self.session.flush()

    async def update_values(self, row: Any, values: dict[str, Any]) -> None:
        for key, value in values.items():
            setattr(row, key, value)
        await self.session.flush()

    # ------------------------------------------------------------------ plans
    async def plans(self, *, only_active: bool) -> list[SellerPlan]:
        query = select(SellerPlan).order_by(SellerPlan.sort_order, SellerPlan.monthly_fee_poisha)
        if only_active:
            query = query.where(SellerPlan.is_active.is_(True))
        return list((await self.session.execute(query)).scalars())

    async def plan(self, plan_id: uuid.UUID) -> SellerPlan | None:
        return await self.session.get(SellerPlan, plan_id)

    async def plan_by_name(self, name: str) -> SellerPlan | None:
        query = select(SellerPlan).where(func.lower(SellerPlan.name) == name.lower())
        return (await self.session.execute(query)).scalar_one_or_none()

    async def active_subscription(
        self, seller_id: uuid.UUID, *, lock: bool = False
    ) -> SellerSubscription | None:
        query = select(SellerSubscription).where(
            SellerSubscription.seller_id == seller_id, SellerSubscription.status == "active"
        )
        if lock:
            query = query.with_for_update()
        query = query.execution_options(populate_existing=True)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def active_plans_of(self, seller_ids: list[uuid.UUID]) -> dict[uuid.UUID, SellerPlan]:
        if not seller_ids:
            return {}
        query = (
            select(SellerSubscription.seller_id, SellerPlan)
            .join(SellerPlan, SellerPlan.id == SellerSubscription.plan_id)
            .where(
                SellerSubscription.seller_id.in_(seller_ids),
                SellerSubscription.status == "active",
            )
        )
        return {seller: plan for seller, plan in (await self.session.execute(query)).all()}

    async def due_for_renewal(self, now: datetime) -> list[uuid.UUID]:
        query = (
            select(SellerSubscription.seller_id)
            .where(SellerSubscription.status == "active", SellerSubscription.ends_at <= now)
            .order_by(SellerSubscription.ends_at)
        )
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ the admin's list
    async def admin_page(
        self,
        status: str | None,
        search: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Seller]:
        query = select(Seller)
        if status:
            query = query.where(Seller.status == status)
        if search:
            like = f"%{search}%"
            query = query.where(
                or_(Seller.name.ilike(like), Seller.slug.ilike(like), Seller.phone.ilike(like))
            )
        if after:
            query = query.where(tuple_(Seller.created_at, Seller.id) < tuple_(*after))
        query = query.order_by(Seller.created_at.desc(), Seller.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())
