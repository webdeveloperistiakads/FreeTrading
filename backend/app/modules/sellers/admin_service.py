"""What an admin does with shops. Used only by this module's admin router.

Phase: 6

Every change writes an audit row with the admin, what changed and the address it came from.
"""

import uuid
from datetime import UTC, datetime

from app.core import events
from app.core.config import get_settings
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.integrations.storage import get_storage
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.sellers.exceptions import InvalidShopStatus, PayoutAccountNotFound, ShopNotFound
from app.modules.sellers.models import Seller
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.schemas import (
    AdminKycOut,
    AdminPayoutAccountOut,
    AdminShopDetail,
    AdminShopRow,
)
from app.modules.sellers.service import (
    SHOP_STATUS_CHANGED,
    SellerAccountsService,
    SellersService,
    require_plans,
)
from app.modules.users.service import UsersService

# the decision an admin takes, and the shop status it may start from
ACTIONS = {
    "approve": ("active", "in_review"),
    "reject": ("rejected", "in_review"),
    "suspend": ("suspended", "active"),
    "reactivate": ("active", "suspended"),
}


class SellerAdminService:
    def __init__(
        self,
        repo: SellersRepository,
        accounts: SellerAccountsService,
        users: UsersService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.accounts = accounts
        self.users = users
        self.admin = admin

    @staticmethod
    def _row(shop: Seller) -> AdminShopRow:
        return AdminShopRow(
            id=shop.id,
            slug=shop.slug,
            shop_name=shop.name,
            status=shop.status,
            phone=shop.phone,
            district=shop.district,
            created_at=shop.created_at,
        )

    async def list_shops(
        self, status: str | None, search: str | None, cursor: str | None, limit: int
    ) -> CursorPage[AdminShopRow]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.admin_page(status, (search or "").strip() or None, after, limit + 1)
        page = rows[:limit]
        more = len(rows) > limit
        return CursorPage(
            items=[self._row(s) for s in page],
            next_cursor=encode_keyset(page[-1].created_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def _shop(self, seller_id: uuid.UUID, *, lock: bool = False) -> Seller:
        shop = await self.repo.get(seller_id, lock=lock)
        if shop is None:
            raise ShopNotFound
        return shop

    async def detail(self, seller_id: uuid.UUID) -> AdminShopDetail:
        shop = await self._shop(seller_id)
        owner = await self.users.get_user(shop.owner_user_id) if shop.owner_user_id else None
        plan = (await self.repo.active_plans_of([shop.id])).get(shop.id)
        rate = (await SellersService(self.repo).commission_rates([shop]))[shop.id]
        kyc = await self.repo.kyc(shop.id)
        seconds = get_settings().SIGNED_URL_SECONDS

        async def link(key: str | None) -> str | None:
            if not key:
                return None
            name = f"{shop.slug}-{key.rsplit('/', 1)[-1]}"
            return await get_storage().presign_get(key, seconds, name)

        kyc_out = None
        if kyc is not None:
            kyc_out = AdminKycOut(
                status=kyc.status,
                nid_number=kyc.nid_number,
                trade_licence_number=kyc.trade_licence_number,
                tin=kyc.tin,
                notes=kyc.notes,
                reviewed_at=kyc.reviewed_at,
                nid_front_url=await link(kyc.nid_front_key),
                nid_back_url=await link(kyc.nid_back_key),
                trade_licence_url=await link(kyc.trade_licence_key),
            )
        return AdminShopDetail(
            **self._row(shop).model_dump(),
            description=shop.description,
            email=shop.email,
            rejection_reason=shop.rejection_reason,
            owner_name=owner.name if owner else None,
            owner_phone=owner.phone if owner else None,
            pickup_name=shop.pickup_name,
            pickup_phone=shop.pickup_phone,
            pickup_district=shop.pickup_district,
            pickup_area=shop.pickup_area,
            pickup_address=shop.pickup_address,
            commission_bps=shop.commission_bps,
            effective_commission_bps=rate,
            plan_name=plan.name if plan else None,
            kyc=kyc_out,
            payout_accounts=[
                AdminPayoutAccountOut(
                    id=a.id,
                    type=a.type,
                    account_name=a.account_name,
                    account_number=a.account_number,
                    bank_name=a.bank_name,
                    branch=a.branch,
                    routing_number=a.routing_number,
                    is_default=a.is_default,
                    verified=a.verified_at is not None,
                )
                for a in await self.repo.payout_accounts(shop.id)
            ],
        )

    async def decide(
        self, seller_id: uuid.UUID, action: str, staff: Staff, reason: str | None = None
    ) -> AdminShopDetail:
        decision, from_status = ACTIONS[action]
        shop = await self._shop(seller_id, lock=True)
        if shop.status != from_status:
            raise InvalidShopStatus(shop.status, decision)
        await self.accounts.review(
            shop.slug, decision, reviewer_id=staff.user_id, reason=reason, ip=staff.ip
        )
        return await self.detail(seller_id)

    async def verify_payout_account(
        self, seller_id: uuid.UUID, account_id: uuid.UUID, staff: Staff
    ) -> AdminShopDetail:
        """The admin checked that the account belongs to the shop: payouts may go to it."""
        shop = await self._shop(seller_id, lock=True)
        account = await self.repo.payout_account(shop.id, account_id)
        if account is None:
            raise PayoutAccountNotFound
        account.verified_at = datetime.now(UTC)
        await self.repo.flush()
        await self._audit(
            staff,
            "payout_account.verify",
            "payout_account",
            account.id,
            after={
                "seller_id": str(shop.id),
                "type": account.type,
                "number_ending": account.account_number[-4:],
            },
        )
        return await self.detail(seller_id)

    async def set_commission(
        self, seller_id: uuid.UUID, commission_bps: int | None, staff: Staff
    ) -> AdminShopDetail:
        """A shop's own rate. None: back to its plan's rate or the default. Orders already
        placed keep the commission they were placed with. Refused while plans are off."""
        require_plans()
        shop = await self._shop(seller_id, lock=True)
        before = shop.commission_bps
        shop.commission_bps = commission_bps
        await self.repo.flush()
        await self._audit(
            staff,
            "seller.commission",
            "seller",
            shop.id,
            before={"commission_bps": before},
            after={"commission_bps": commission_bps},
        )
        await events.publish(SHOP_STATUS_CHANGED, {"seller_id": str(shop.id)})
        return await self.detail(seller_id)

    async def _audit(
        self,
        staff: Staff,
        action: str,
        entity: str,
        entity_id: uuid.UUID,
        *,
        before: dict[str, object] | None = None,
        after: dict[str, object] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type=entity,
            entity_id=str(entity_id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
