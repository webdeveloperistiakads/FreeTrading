"""Business rules for sellers; the only place other modules may call.

Phase: 3 (shop cards), 5 (the Seller Center)

SellersService         read only facts other modules need (cards, who is active, contacts)
SellerAccountsService  everything a shop manages about itself: registration, shop profile, KYC,
                       payout accounts, team, and the messages sent to a shop
"""

import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from app.core import events
from app.core.commission import commission_rate
from app.core.company import get_company
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.permissions import Role
from app.core.phone import normalize_phone
from app.core.storage_urls import public_url
from app.integrations.storage import get_storage
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.notifications.service import NotificationsService
from app.modules.sellers.exceptions import (
    AlreadyOnPlan,
    AlreadySeller,
    CannotRemoveOwner,
    InvalidDocument,
    InvalidPayoutAccount,
    InvalidShopStatus,
    KycIncomplete,
    KycLocked,
    MemberNotFound,
    NotASeller,
    OwnerOnly,
    PayoutAccountNotFound,
    PermissionMissing,
    PlanNameTaken,
    PlanNotFound,
    PlansOff,
    ShopNotActive,
    ShopNotFound,
    UserNotFound,
)
from app.modules.sellers.models import (
    Seller,
    SellerKyc,
    SellerMember,
    SellerPayoutAccount,
    SellerPlan,
    SellerSubscription,
)
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.schemas import (
    KycIn,
    KycOut,
    KycUploadUrlOut,
    MemberIn,
    MemberOut,
    MyPlansOut,
    PayoutAccountIn,
    PayoutAccountOut,
    PayoutTarget,
    Permissions,
    PickupPoint,
    PlanFeatures,
    PlanIn,
    PlanOut,
    RegisterIn,
    SellerContact,
    SellerContext,
    SellerNotificationOut,
    SellerSummary,
    ShopOut,
    ShopStats,
    ShopUpdateIn,
    SubscriptionPeriod,
)
from app.modules.users.schemas import CurrentUser
from app.modules.users.service import UsersService

# Published after a shop's status changes (catalog drops its cached pages).
SHOP_STATUS_CHANGED = "shop_status_changed"
# Published when a shop or an admin should get a text message: {"phone", "text"}.
SHOP_SMS = "shop_sms"

KYC_MAX_BYTES = 8 * 1024 * 1024
KYC_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "application/pdf": "pdf"}
_MAGIC = {"jpg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "pdf": b"%PDF-"}
OWNER_PERMISSIONS = Permissions(products=True, orders=True, money=True)


def _initials(name: str) -> str:
    words = [w for w in name.split() if w]
    return "".join(w[0] for w in words[:2]).upper() or "?"


def shop_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80] or "shop"


def mask_account(number: str) -> str:
    return f"••••{number[-4:]}"


def require_permission(context: SellerContext, permission: str) -> None:
    """Owners may do everything; staff only what the owner allowed."""
    if not context.is_owner and not getattr(context.permissions, permission):
        raise PermissionMissing(permission)


def require_owner(context: SellerContext) -> None:
    if not context.is_owner:
        raise OwnerOnly


class SellersService:
    """Facts about shops that other modules need."""

    def __init__(self, repo: SellersRepository) -> None:
        self.repo = repo

    @staticmethod
    def _summary(row: Seller) -> SellerSummary:
        return SellerSummary(
            id=row.id,
            slug=row.slug,
            name=row.name,
            initials=_initials(row.name),
            verified=row.verified,
            rating_avg=float(row.rating_avg),
            positive_pct=row.positive_pct,
            ships_in_48h_pct=row.ships_in_48h_pct,
            return_rate_pct=row.return_rate_pct,
            district=row.district,
            logo_url=public_url(row.logo_key),
            orders_count=row.stats_orders,
        )

    async def set_stats(self, stats: dict[uuid.UUID, ShopStats]) -> int:
        """Store the numbers worked out from real orders. Shops without orders are left as
        they are. Rating and positive percent need reviews, which come later."""
        for row in await self.repo.get_many(list(stats)):
            found = stats[row.id]
            row.stats_orders = found.orders_count
            row.ships_in_48h_pct = found.ships_in_48h_pct
            row.return_rate_pct = found.return_rate_pct
        await self.repo.flush()
        return len(stats)

    async def set_rating(self, seller_id: uuid.UUID, average: float, positive_pct: int) -> None:
        """The shop's stars, from the reviews of its products."""
        for row in await self.repo.get_many([seller_id]):
            row.rating_avg, row.positive_pct = round(average, 2), positive_pct
        await self.repo.flush()

    async def get_summaries(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, SellerSummary]:
        return {row.id: self._summary(row) for row in await self.repo.get_many(ids)}

    async def get_summary(self, seller_id: uuid.UUID) -> SellerSummary | None:
        return (await self.get_summaries([seller_id])).get(seller_id)

    async def public_cards(self, cursor: str | None, limit: int) -> CursorPage[SellerSummary]:
        """The shop cards of the storefront: open shops only."""
        after = None
        if cursor:
            name, last_id = decode_keyset(cursor)
            try:
                after = (name, uuid.UUID(last_id))
            except ValueError as exc:
                raise AppError("invalid_cursor", "The cursor is not valid.", 400) from exc
        rows = await self.repo.active_page(after, limit + 1)
        page = rows[:limit]
        more = encode_keyset(page[-1].name, str(page[-1].id)) if len(rows) > limit else None
        return CursorPage(items=[self._summary(row) for row in page], next_cursor=more)

    async def public_card(self, slug: str) -> SellerSummary:
        row = await self.repo.get_by_slug(slug)
        if row is None or not row.is_active:
            raise ShopNotFound
        return self._summary(row)

    async def require_exists(self, seller_id: uuid.UUID) -> None:
        if await self.repo.get(seller_id) is None:
            raise ShopNotFound

    async def commission_rates(self, rows: list[Seller]) -> dict[uuid.UUID, int]:
        """What each shop pays on a new order (app/core/commission.py)."""
        plans = {}
        if get_settings().PLANS_ENABLED:
            plans = await self.repo.active_plans_of(
                [r.id for r in rows if r.commission_bps is None]
            )
        return {
            r.id: commission_rate(
                r.commission_bps, plans[r.id].commission_bps if r.id in plans else None
            )
            for r in rows
        }

    async def product_limit(self, seller_id: uuid.UUID) -> int | None:
        """How many products the shop's plan allows. None: no limit (also without a plan, and
        while plans are off)."""
        if not get_settings().PLANS_ENABLED:
            return None
        plan = (await self.repo.active_plans_of([seller_id])).get(seller_id)
        return plan.product_limit if plan else None

    async def contacts(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, SellerContact]:
        rows = await self.repo.get_many(ids)
        rates = await self.commission_rates(rows)
        return {
            row.id: SellerContact(
                seller_id=row.id,
                shop_name=row.name,
                slug=row.slug,
                owner_user_id=row.owner_user_id,
                phone=row.phone,
                commission_bps=rates[row.id],
            )
            for row in rows
        }

    async def pickup_point(self, seller_id: uuid.UUID) -> PickupPoint | None:
        """Where a courier collects the shop's parcels, or None when the shop has not said."""
        row = await self.repo.get(seller_id)
        if row is None or not (
            row.pickup_name
            and row.pickup_phone
            and row.pickup_district
            and row.pickup_area
            and row.pickup_address
        ):
            return None
        return PickupPoint(
            shop_name=row.name,
            name=row.pickup_name,
            phone=row.pickup_phone,
            district=row.pickup_district,
            area=row.pickup_area,
            address=row.pickup_address,
        )

    async def require_active(self, seller_id: uuid.UUID) -> None:
        row = await self.repo.get(seller_id)
        if row is None or row.status != "active":
            raise ShopNotActive

    async def inactive_seller_ids(self) -> list[uuid.UUID]:
        """Products of these shops never show in public lists."""
        return await self.repo.inactive_ids()

    async def upsert_seller(self, slug: str, values: dict[str, Any]) -> uuid.UUID:
        """Create or update a shop by slug (used by the seed script; seeded shops are active)."""
        return (await self.repo.upsert(slug, values)).id

    async def id_for_slug(self, slug: str) -> uuid.UUID | None:
        row = await self.repo.get_by_slug(slug)
        return row.id if row else None


class SellerAccountsService:
    """What a shop manages about itself. Every method takes the caller's SellerContext, and every
    read goes through the shop's own id."""

    def __init__(
        self,
        repo: SellersRepository,
        users: UsersService,
        notifications: NotificationsService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.users = users
        self.notifications = notifications
        self.admin = admin

    # ------------------------------------------------------------------ who is calling
    async def context(self, user: CurrentUser) -> SellerContext:
        """The shop this person works in. Raises not_a_seller (403)."""
        found = await self.repo.membership(user.id)
        if found is None:
            raise NotASeller
        member, shop = found
        permissions = (
            OWNER_PERMISSIONS
            if member.role == "owner"
            else Permissions.model_validate(member.permissions)
        )
        return SellerContext(
            user=user,
            seller_id=shop.id,
            role=member.role,
            permissions=permissions,
            shop_status=shop.status,
        )

    # ------------------------------------------------------------------ shop
    async def _shop(self, seller_id: uuid.UUID, *, lock: bool = False) -> Seller:
        row = await self.repo.get(seller_id, lock=lock)
        if row is None:
            raise ShopNotFound
        return row

    async def _shop_out(self, row: Seller, role: str, permissions: Permissions) -> ShopOut:
        commission_bps = (await SellersService(self.repo).commission_rates([row]))[row.id]
        return ShopOut(
            id=row.id,
            slug=row.slug,
            shop_name=row.name,
            description=row.description,
            phone=row.phone,
            email=row.email,
            district=row.district,
            logo_key=row.logo_key,
            logo_url=public_url(row.logo_key),
            banner_key=row.banner_key,
            banner_url=public_url(row.banner_key),
            pickup_name=row.pickup_name,
            pickup_phone=row.pickup_phone,
            pickup_district=row.pickup_district,
            pickup_area=row.pickup_area,
            pickup_address=row.pickup_address,
            status=row.status,
            rejection_reason=row.rejection_reason,
            commission_bps=commission_bps,
            rating_avg=float(row.rating_avg),
            my_role=role,
            my_permissions=permissions,
        )

    async def register(self, user: CurrentUser, data: RegisterIn) -> ShopOut:
        """A logged in person opens a shop and becomes its owner. It waits for KYC."""
        if await self.repo.membership(user.id) is not None:
            raise AlreadySeller
        base = shop_slug(data.shop_name)
        slug = base
        while await self.repo.get_by_slug(slug) is not None:
            slug = f"{base}-{secrets.token_hex(2)}"
        shop = Seller(
            name=data.shop_name,
            slug=slug,
            owner_user_id=user.id,
            status="pending_kyc",
            is_active=False,
            verified=False,
            phone=data.phone,
            email=data.email,
            district=data.district,
            description=data.description.strip(),
        )
        await self.repo.add(shop)
        await self.repo.add(
            SellerMember(seller_id=shop.id, user_id=user.id, role="owner", permissions={})
        )
        await self.users.add_role(user.id, Role.SELLER_OWNER)
        return await self._shop_out(shop, "owner", OWNER_PERMISSIONS)

    async def get_shop(self, context: SellerContext) -> ShopOut:
        shop = await self._shop(context.seller_id)
        return await self._shop_out(shop, context.role, context.permissions)

    async def update_shop(self, context: SellerContext, data: ShopUpdateIn) -> ShopOut:
        require_owner(context)
        shop = await self._shop(context.seller_id)
        values = data.model_dump(exclude_unset=True)
        if "shop_name" in values:
            name = values.pop("shop_name")
            if name:
                values["name"] = name
        if values.get("description") is None:
            values.pop("description", None)
        await self.repo.update_values(shop, values)
        await events.publish(SHOP_STATUS_CHANGED, {"seller_id": str(shop.id)})
        return await self._shop_out(shop, context.role, context.permissions)

    # ------------------------------------------------------------------ KYC
    @staticmethod
    def _kyc_prefix(seller_id: uuid.UUID) -> str:
        return f"private/kyc/{seller_id}/"

    async def payout_target(self, seller_id: uuid.UUID) -> PayoutTarget | None:
        """Where to send an open shop's money: its verified default account, else its newest
        verified one. None when the shop is not active or nothing is verified."""
        shop = await self.repo.get(seller_id)
        if shop is None or shop.status != "active":
            return None
        verified = [a for a in await self.repo.payout_accounts(seller_id) if a.verified_at]
        if not verified:
            return None
        chosen = next(
            (a for a in verified if a.is_default),
            max(verified, key=lambda a: (a.created_at, str(a.id))),
        )
        return PayoutTarget(
            type=chosen.type,
            account_name=chosen.account_name,
            account_number=chosen.account_number,
            bank_name=chosen.bank_name,
            branch=chosen.branch,
            routing_number=chosen.routing_number,
        )

    async def kyc_upload_url(
        self, context: SellerContext, content_type: str, size_bytes: int
    ) -> KycUploadUrlOut:
        require_owner(context)
        if size_bytes > KYC_MAX_BYTES:
            raise InvalidDocument("The file is bigger than 8 MB.")
        seconds = get_settings().SIGNED_URL_SECONDS
        key = f"{self._kyc_prefix(context.seller_id)}{uuid.uuid4().hex}.{KYC_EXTENSIONS[content_type]}"
        url = await get_storage().presign_put(key, content_type, seconds)
        return KycUploadUrlOut(
            upload_url=url,
            key=key,
            headers={"Content-Type": content_type},
            expires_in_seconds=seconds,
            max_bytes=KYC_MAX_BYTES,
        )

    async def _check_document(self, seller_id: uuid.UUID, key: str) -> None:
        """The file is the shop's own, small enough, and really what its name says."""
        if not key.startswith(self._kyc_prefix(seller_id)) or ".." in key:
            raise InvalidDocument("Upload the file first.")
        storage = get_storage()
        size = await storage.size(key)
        if size is None:
            raise InvalidDocument("Upload the file first.")
        if size > KYC_MAX_BYTES:
            await storage.delete(key)
            raise InvalidDocument("The file is bigger than 8 MB.")
        data = await storage.get(key) or b""
        magic = _MAGIC.get(key.rsplit(".", 1)[-1])
        if magic is None or not data.startswith(magic):
            await storage.delete(key)
            raise InvalidDocument

    @staticmethod
    def _kyc_out(row: SellerKyc | None) -> KycOut:
        if row is None:
            return KycOut(
                status="draft",
                nid_number=None,
                nid_front_key=None,
                nid_back_key=None,
                trade_licence_number=None,
                trade_licence_key=None,
                tin=None,
                submitted_at=None,
                reviewed_at=None,
                notes=None,
            )
        return KycOut(
            status=row.status,
            nid_number=row.nid_number,
            nid_front_key=row.nid_front_key,
            nid_back_key=row.nid_back_key,
            trade_licence_number=row.trade_licence_number,
            trade_licence_key=row.trade_licence_key,
            tin=row.tin,
            submitted_at=row.submitted_at,
            reviewed_at=row.reviewed_at,
            notes=row.notes,
        )

    async def get_kyc(self, context: SellerContext) -> KycOut:
        require_owner(context)
        return self._kyc_out(await self.repo.kyc(context.seller_id))

    async def save_kyc(self, context: SellerContext, data: KycIn) -> KycOut:
        require_owner(context)
        shop = await self._shop(context.seller_id, lock=True)
        if shop.status not in ("pending_kyc", "rejected"):
            raise KycLocked
        values = {k: v for k, v in data.model_dump(exclude_unset=True).items()}
        for field in ("nid_front_key", "nid_back_key", "trade_licence_key"):
            if values.get(field):
                await self._check_document(shop.id, values[field])
        row = await self.repo.kyc(shop.id)
        if row is None:
            row = SellerKyc(seller_id=shop.id, status="draft")
            await self.repo.add(row)
        await self.repo.update_values(row, {**values, "status": "draft"})
        return self._kyc_out(row)

    async def submit_kyc(self, context: SellerContext) -> KycOut:
        require_owner(context)
        shop = await self._shop(context.seller_id, lock=True)
        if shop.status not in ("pending_kyc", "rejected"):
            raise KycLocked
        row = await self.repo.kyc(shop.id)
        needed = (
            "nid_number",
            "nid_front_key",
            "nid_back_key",
            "trade_licence_number",
            "trade_licence_key",
        )
        missing = [f for f in needed if row is None or not getattr(row, f)]
        if row is None or missing:
            raise KycIncomplete(missing)
        row.status, row.submitted_at, row.notes = "in_review", datetime.now(UTC), None
        shop.status, shop.rejection_reason = "in_review", None
        await self.repo.flush()
        for admin_id in await self.users.ids_with_role(Role.ADMIN):
            await self.notifications.record_in_app(
                template="admin_kyc_submitted",
                text=f"{shop.name} sent documents for review.",
                user_id=admin_id,
                payload={"seller_id": str(shop.id)},
            )
        await events.publish(SHOP_STATUS_CHANGED, {"seller_id": str(shop.id)})
        return self._kyc_out(row)

    async def review(
        self,
        slug: str,
        decision: str,
        *,
        reviewer_id: uuid.UUID | None = None,
        reason: str | None = None,
        ip: str | None = None,
    ) -> None:
        """Approve, reject or suspend a shop (the admin endpoints and scripts/review.py)."""
        allowed = {
            "active": {"in_review", "suspended"},
            "rejected": {"in_review"},
            "suspended": {"active"},
        }
        found = await self.repo.get_by_slug(slug)
        if found is None:
            raise ShopNotFound
        shop = await self._shop(found.id, lock=True)
        if shop.status not in allowed.get(decision, set()):
            raise InvalidShopStatus(shop.status, decision)
        before = shop.status
        shop.status = decision
        shop.is_active = decision == "active"
        shop.verified = shop.verified or decision == "active"
        shop.rejection_reason = reason if decision != "active" else None
        row = await self.repo.kyc(shop.id)
        if row is not None and decision in ("active", "rejected"):
            row.status = "approved" if decision == "active" else "rejected"
            row.reviewed_by, row.reviewed_at = reviewer_id, datetime.now(UTC)
            row.notes = reason
        await self.repo.flush()
        await self.admin.record_audit(
            action="seller.review",
            entity_type="seller",
            entity_id=str(shop.id),
            actor_user_id=reviewer_id,
            actor_role="admin",
            before={"status": before},
            after={"status": decision, "reason": reason},
            ip=ip,
        )
        words = {
            "active": "is approved. You can now publish products.",
            "rejected": f"was not approved. {reason or 'Check your documents and send them again.'}",
            "suspended": f"is suspended. Contact {get_company().name} support.",
        }
        await self.notify_shop(
            shop.id, "shop_review", f"{get_company().name}: your shop {shop.name} {words[decision]}"
        )
        await events.publish(SHOP_STATUS_CHANGED, {"seller_id": str(shop.id)})

    # ------------------------------------------------------------------ messages to a shop
    async def notify_shop(self, seller_id: uuid.UUID, template: str, text: str) -> None:
        """An in-app notification, and an SMS to the shop phone after the commit."""
        shop = await self._shop(seller_id)
        await self.notifications.record_in_app(
            template=template, text=text, seller_id=seller_id, user_id=shop.owner_user_id
        )
        if shop.phone:
            await events.publish(SHOP_SMS, {"phone": shop.phone, "text": text})

    async def notify_in_app(self, seller_id: uuid.UUID, template: str, text: str) -> None:
        """A message in the Seller Center only (no SMS)."""
        shop = await self._shop(seller_id)
        await self.notifications.record_in_app(
            template=template, text=text, seller_id=seller_id, user_id=shop.owner_user_id
        )

    async def notify_new_order(
        self, seller_id: uuid.UUID, number: str, amount_poisha: int, *, paid_online: bool = False
    ) -> None:
        how = "paid online" if paid_online else "cash on delivery"
        await self.notify_shop(
            seller_id,
            "seller_new_order",
            f"{get_company().name}: new order {number}, {format_tk(amount_poisha)} {how}. "
            f"Confirm it at {get_settings().site_link('/seller/orders')}",
        )

    async def list_notifications(
        self, context: SellerContext, limit: int = 20
    ) -> list[SellerNotificationOut]:
        rows = await self.notifications.for_seller(context.seller_id, limit)
        return [
            SellerNotificationOut(
                id=r.id,
                template=r.template,
                text=str(r.payload.get("text", "")),
                created_at=r.created_at,
            )
            for r in rows
        ]

    # ------------------------------------------------------------------ payout accounts
    @staticmethod
    def _account_out(row: SellerPayoutAccount) -> PayoutAccountOut:
        return PayoutAccountOut(
            id=row.id,
            type=row.type,
            account_name=row.account_name,
            account_number_masked=mask_account(row.account_number),
            bank_name=row.bank_name,
            branch=row.branch,
            routing_number=row.routing_number,
            is_default=row.is_default,
            verified=row.verified_at is not None,
        )

    @staticmethod
    def _account_values(data: PayoutAccountIn) -> dict[str, Any]:
        values = data.model_dump(exclude={"is_default"})
        if data.type in ("bkash", "nagad"):
            phone = normalize_phone(data.account_number)
            if phone is None:
                raise InvalidPayoutAccount("Enter a Bangladesh mobile number, like 01712345678.")
            values.update(account_number=phone, bank_name=None, branch=None, routing_number=None)
        else:
            number = data.account_number.replace(" ", "").replace("-", "")
            if not number.isdigit():
                raise InvalidPayoutAccount("A bank account number has digits only.")
            if not data.bank_name or not data.branch:
                raise InvalidPayoutAccount("Add the bank name and the branch.")
            values["account_number"] = number
        return values

    async def _audit_money(
        self,
        context: SellerContext,
        action: str,
        entity_id: uuid.UUID,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
        ip: str | None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type="seller_payout_account",
            entity_id=str(entity_id),
            actor_user_id=context.user.id,
            actor_role=f"seller_{context.role}",
            before=before,
            after=after,
            ip=ip,
        )

    @staticmethod
    def _audit_view(row: SellerPayoutAccount) -> dict[str, Any]:
        return {
            "type": row.type,
            "account_name": row.account_name,
            "account_number": mask_account(row.account_number),
            "is_default": row.is_default,
        }

    async def list_payout_accounts(self, context: SellerContext) -> list[PayoutAccountOut]:
        require_permission(context, "money")
        return [self._account_out(r) for r in await self.repo.payout_accounts(context.seller_id)]

    async def add_payout_account(
        self, context: SellerContext, data: PayoutAccountIn, ip: str | None = None
    ) -> PayoutAccountOut:
        require_permission(context, "money")
        values = self._account_values(data)
        await self._shop(context.seller_id, lock=True)  # one default at a time
        existing = await self.repo.payout_accounts(context.seller_id)
        default = data.is_default or not existing
        if default:
            await self.repo.clear_default_payout(context.seller_id)
        row = SellerPayoutAccount(seller_id=context.seller_id, is_default=default, **values)
        await self.repo.add(row)
        await self._audit_money(
            context, "payout_account.add", row.id, None, self._audit_view(row), ip
        )
        return self._account_out(row)

    async def update_payout_account(
        self,
        context: SellerContext,
        account_id: uuid.UUID,
        data: PayoutAccountIn,
        ip: str | None = None,
    ) -> PayoutAccountOut:
        require_permission(context, "money")
        values = self._account_values(data)
        await self._shop(context.seller_id, lock=True)
        row = await self.repo.payout_account(context.seller_id, account_id)
        if row is None:
            raise PayoutAccountNotFound
        before = self._audit_view(row)
        if data.is_default and not row.is_default:
            await self.repo.clear_default_payout(context.seller_id)
        # a changed account has to be checked again
        await self.repo.update_values(
            row,
            {**values, "is_default": data.is_default or row.is_default, "verified_at": None},
        )
        await self._audit_money(
            context, "payout_account.change", row.id, before, self._audit_view(row), ip
        )
        return self._account_out(row)

    async def delete_payout_account(
        self, context: SellerContext, account_id: uuid.UUID, ip: str | None = None
    ) -> None:
        require_permission(context, "money")
        await self._shop(context.seller_id, lock=True)
        row = await self.repo.payout_account(context.seller_id, account_id)
        if row is None:
            raise PayoutAccountNotFound
        before, was_default = self._audit_view(row), row.is_default
        await self.repo.soft_delete_payout(row)
        if was_default:
            remaining = await self.repo.payout_accounts(context.seller_id)
            if remaining:
                await self.repo.update_values(remaining[0], {"is_default": True})
        await self._audit_money(context, "payout_account.remove", row.id, before, None, ip)

    # ------------------------------------------------------------------ team
    async def _member_out(self, member: SellerMember) -> MemberOut:
        user = await self.users.get_user(member.user_id)
        return MemberOut(
            id=member.id,
            user_id=member.user_id,
            name=user.name if user else "",
            phone=user.phone if user else None,
            role=member.role,
            permissions=OWNER_PERMISSIONS
            if member.role == "owner"
            else Permissions.model_validate(member.permissions),
        )

    async def list_members(self, context: SellerContext) -> list[MemberOut]:
        require_owner(context)
        return [await self._member_out(m) for m in await self.repo.members(context.seller_id)]

    async def add_member(self, context: SellerContext, data: MemberIn) -> MemberOut:
        """Invite a person who already has a Freya account, as staff."""
        require_owner(context)
        user = await self.users.get_by_phone(data.phone)
        if user is None:
            raise UserNotFound
        if await self.repo.membership(user.id) is not None:
            raise AlreadySeller("That person already belongs to a shop.")
        member = SellerMember(
            seller_id=context.seller_id,
            user_id=user.id,
            role="staff",
            permissions=data.permissions.model_dump(),
        )
        await self.repo.add(member)
        await self.users.add_role(user.id, Role.SELLER_STAFF)
        return await self._member_out(member)

    async def remove_member(self, context: SellerContext, member_id: uuid.UUID) -> None:
        require_owner(context)
        member = await self.repo.get_member(context.seller_id, member_id)
        if member is None:
            raise MemberNotFound
        if member.role == "owner":
            raise CannotRemoveOwner
        await self.repo.delete_member(member)
        await self.users.remove_role(member.user_id, Role.SELLER_STAFF)


def require_plans() -> None:
    """Refuses to set a shop's rate, change a plan or put a shop on one while plans are off."""
    settings = get_settings()
    if not settings.PLANS_ENABLED:
        raise PlansOff(settings.COMMISSION_RATE_BPS)


class PlansService:
    """Subscription plans, and which shop is on which."""

    PERIOD = timedelta(days=30)

    def __init__(self, repo: SellersRepository, admin: AdminService) -> None:
        self.repo = repo
        self.admin = admin

    @staticmethod
    def _out(row: SellerPlan) -> PlanOut:
        return PlanOut(
            id=row.id,
            name=row.name,
            monthly_fee_poisha=row.monthly_fee_poisha,
            monthly_fee_display=format_tk(row.monthly_fee_poisha),
            commission_bps=row.commission_bps,
            product_limit=row.product_limit,
            features=PlanFeatures.model_validate(row.features),
            sort_order=row.sort_order,
            is_active=row.is_active,
        )

    async def public_plans(self) -> list[PlanOut]:
        if not get_settings().PLANS_ENABLED:
            return []
        return [self._out(p) for p in await self.repo.plans(only_active=True)]

    async def my_plans(self, context: SellerContext) -> MyPlansOut:
        shop = await self.repo.get(context.seller_id)
        if shop is None:
            raise ShopNotFound
        current = (
            await self.repo.active_subscription(context.seller_id)
            if get_settings().PLANS_ENABLED
            else None
        )
        rates = await SellersService(self.repo).commission_rates([shop])
        return MyPlansOut(
            plans=await self.public_plans(),
            current_plan_id=current.plan_id if current else None,
            current_ends_at=current.ends_at if current else None,
            commission_bps=rates[shop.id],
        )

    async def subscribe(self, seller_id: uuid.UUID, plan_id: uuid.UUID) -> SubscriptionPeriod:
        """Start a plan now (the running one ends). The caller charges the fee."""
        require_plans()
        plan = await self.repo.plan(plan_id)
        if plan is None or not plan.is_active:
            raise PlanNotFound
        shop = await self.repo.get(seller_id, lock=True)
        if shop is None:
            raise ShopNotFound
        if shop.status != "active":
            raise ShopNotActive
        now = datetime.now(UTC)
        current = await self.repo.active_subscription(seller_id, lock=True)
        if current is not None:
            if current.plan_id == plan_id:
                raise AlreadyOnPlan
            current.status, current.ends_at = "ended", now
            await self.repo.flush()
        row = SellerSubscription(
            seller_id=seller_id,
            plan_id=plan_id,
            starts_at=now,
            ends_at=now + self.PERIOD,
            status="active",
        )
        await self.repo.add(row)
        shop.plan_id = plan_id
        await self.repo.flush()
        return self._period(row, plan, now)

    async def sellers_due_for_renewal(self) -> list[uuid.UUID]:
        if not get_settings().PLANS_ENABLED:
            return []  # nothing is charged and nothing is changed while plans are off
        return await self.repo.due_for_renewal(datetime.now(UTC))

    async def renew(self, seller_id: uuid.UUID) -> SubscriptionPeriod | None:
        """The next month of a plan that ran out. None when there is nothing to charge: not due,
        or the plan was withdrawn (the subscription then expires)."""
        if not get_settings().PLANS_ENABLED:
            return None
        row = await self.repo.active_subscription(seller_id, lock=True)
        now = datetime.now(UTC)
        if row is None or row.ends_at > now:
            return None
        plan = await self.repo.plan(row.plan_id)
        shop = await self.repo.get(seller_id, lock=True)
        if plan is None or not plan.is_active or shop is None or shop.status != "active":
            row.status = "expired"
            if shop is not None:
                shop.plan_id = None
            await self.repo.flush()
            return None
        start = row.ends_at
        row.ends_at = start + self.PERIOD
        await self.repo.flush()
        return self._period(row, plan, start)

    def _period(
        self, row: SellerSubscription, plan: SellerPlan, period_start: datetime
    ) -> SubscriptionPeriod:
        return SubscriptionPeriod(
            subscription_id=row.id,
            plan_id=plan.id,
            plan_name=plan.name,
            monthly_fee_poisha=plan.monthly_fee_poisha,
            starts_at=row.starts_at,
            ends_at=row.ends_at,
            period_starts_at=period_start,
        )

    # ------------------------------------------------------------------ admin
    async def seed_plan(self, data: PlanIn) -> bool:
        """For the seed script: add a demo plan unless one with this name exists (an admin's
        changes are never overwritten)."""
        if await self.repo.plan_by_name(data.name) is not None:
            return False
        await self.repo.add(SellerPlan(**data.model_dump(mode="json")))
        return True

    async def all_plans(self) -> list[PlanOut]:
        return [self._out(p) for p in await self.repo.plans(only_active=False)]

    async def save_plan(
        self, data: PlanIn, staff: Staff, plan_id: uuid.UUID | None = None
    ) -> PlanOut:
        require_plans()
        row = await self.repo.plan(plan_id) if plan_id else None
        if plan_id and row is None:
            raise PlanNotFound
        same_name = await self.repo.plan_by_name(data.name)
        if same_name is not None and (row is None or same_name.id != row.id):
            raise PlanNameTaken
        before = self._out(row).model_dump(mode="json") if row else None
        values = data.model_dump(mode="json")
        if row is None:
            row = SellerPlan(**values)
            await self.repo.add(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
            await self.repo.flush()
        out = self._out(row)
        await self.admin.record_audit(
            action="plan.change" if before else "plan.add",
            entity_type="seller_plan",
            entity_id=str(row.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=out.model_dump(mode="json"),
            ip=staff.ip,
        )
        return out

    async def retire_plan(self, plan_id: uuid.UUID, staff: Staff) -> None:
        """A plan is never removed: it is switched off, and running months finish."""
        require_plans()
        row = await self.repo.plan(plan_id)
        if row is None:
            raise PlanNotFound
        row.is_active = False
        await self.repo.flush()
        await self.admin.record_audit(
            action="plan.retire",
            entity_type="seller_plan",
            entity_id=str(row.id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            after={"is_active": False},
            ip=staff.ip,
        )
