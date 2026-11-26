"""Pydantic request and response models for sellers.

Phase: 3 (shop cards), 5 (the Seller Center)
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.modules.users.schemas import BdPhone, CurrentUser

SellerStatus = Literal["pending_kyc", "in_review", "active", "suspended", "rejected"]
MemberRole = Literal["owner", "staff"]
Permission = Literal["products", "orders", "money"]
KycStatus = Literal["draft", "in_review", "approved", "rejected"]
PayoutType = Literal["bkash", "nagad", "bank"]
KycContentType = Literal["image/jpeg", "image/png", "application/pdf"]

ShopName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SellerSummary(ModuleSchema):
    """The shop card shown on product pages."""

    id: uuid.UUID
    slug: str
    name: str
    initials: str
    verified: bool
    rating_avg: float
    positive_pct: int
    ships_in_48h_pct: int
    return_rate_pct: int
    district: str | None
    logo_url: str | None = None
    # Parcels the two delivery numbers come from. 0: a new shop, show a dash.
    orders_count: int = 0


class Permissions(BaseModel):
    products: bool = False
    orders: bool = False
    money: bool = False


@dataclass(frozen=True)
class SellerContext:
    """The person calling a /seller endpoint, and the shop they work in."""

    user: CurrentUser
    seller_id: uuid.UUID
    role: str
    permissions: Permissions
    shop_status: str

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"


@dataclass(frozen=True)
class SellerContact:
    seller_id: uuid.UUID
    shop_name: str
    slug: str
    owner_user_id: uuid.UUID | None
    phone: str | None
    commission_bps: int


@dataclass(frozen=True)
class PickupPoint:
    shop_name: str
    name: str
    phone: str
    district: str
    area: str
    address: str


# --------------------------------------------------------------------------- shop
ShopStatus = Literal["pending_kyc", "in_review", "active", "suspended", "rejected"]


class RegisterIn(BaseModel):
    shop_name: ShopName
    phone: BdPhone
    email: EmailStr | None = None
    district: Short | None = None
    description: str = Field(default="", max_length=2000)


class ShopUpdateIn(BaseModel):
    shop_name: ShopName | None = None
    description: str | None = Field(default=None, max_length=2000)
    phone: BdPhone | None = None
    email: EmailStr | None = None
    district: Short | None = None
    logo_key: str | None = Field(default=None, max_length=255)
    banner_key: str | None = Field(default=None, max_length=255)
    pickup_name: Short | None = None
    pickup_phone: BdPhone | None = None
    pickup_district: Short | None = None
    pickup_area: Short | None = None
    pickup_address: Line | None = None

    @field_validator("logo_key", "banner_key")
    @classmethod
    def _processed_image(cls, value: str | None) -> str | None:
        if value is not None and (not value.startswith("images/") or ".." in value):
            raise ValueError("Upload the picture first and send its processed key.")
        return value


class ShopOut(BaseModel):
    id: uuid.UUID
    slug: str
    shop_name: str
    description: str
    phone: str | None
    email: str | None
    district: str | None
    logo_key: str | None
    logo_url: str | None
    banner_key: str | None
    banner_url: str | None
    pickup_name: str | None
    pickup_phone: str | None
    pickup_district: str | None
    pickup_area: str | None
    pickup_address: str | None
    status: SellerStatus
    rejection_reason: str | None
    commission_bps: int
    rating_avg: float
    my_role: MemberRole
    my_permissions: Permissions


# --------------------------------------------------------------------------- KYC
class KycUploadUrlIn(BaseModel):
    content_type: KycContentType
    size_bytes: int = Field(gt=0)


class KycUploadUrlOut(BaseModel):
    upload_url: str
    key: str
    method: Literal["PUT"] = "PUT"
    headers: dict[str, str]
    expires_in_seconds: int
    max_bytes: int


class KycIn(BaseModel):
    nid_number: Annotated[str, StringConstraints(strip_whitespace=True)] | None = None
    nid_front_key: str | None = Field(default=None, max_length=255)
    nid_back_key: str | None = Field(default=None, max_length=255)
    trade_licence_number: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)] | None
    ) = None
    trade_licence_key: str | None = Field(default=None, max_length=255)
    tin: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] | None = None

    @field_validator("nid_number")
    @classmethod
    def _nid(cls, value: str | None) -> str | None:
        if value is not None and not (value.isdigit() and len(value) in (10, 17)):
            raise ValueError("The NID number has 10 or 17 digits.")
        return value


class KycOut(BaseModel):
    status: KycStatus
    nid_number: str | None
    nid_front_key: str | None
    nid_back_key: str | None
    trade_licence_number: str | None
    trade_licence_key: str | None
    tin: str | None
    submitted_at: datetime | None
    reviewed_at: datetime | None
    notes: str | None


# --------------------------------------------------------------------------- payout accounts
class PayoutAccountIn(BaseModel):
    type: PayoutType
    account_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
    ]
    account_number: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=34)
    ]
    bank_name: Short | None = None
    branch: Short | None = None
    routing_number: str | None = Field(default=None, pattern=r"^\d{9}$")
    is_default: bool = False


class PayoutAccountOut(BaseModel):
    id: uuid.UUID
    type: PayoutType
    account_name: str
    # Only the last four characters are shown.
    account_number_masked: str
    bank_name: str | None
    branch: str | None
    routing_number: str | None
    is_default: bool
    verified: bool


# --------------------------------------------------------------------------- team
class MemberIn(BaseModel):
    phone: BdPhone
    permissions: Permissions = Permissions(orders=True)


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    phone: str | None
    role: MemberRole
    permissions: Permissions


class SellerNotificationOut(BaseModel):
    id: uuid.UUID
    template: str
    text: str
    created_at: datetime


class PlanFeatures(BaseModel):
    tagline: str = Field(default="", max_length=200)
    badge: str = Field(default="", max_length=40)
    included: list[Annotated[str, StringConstraints(max_length=120)]] = Field(
        default_factory=list, max_length=20
    )
    excluded: list[Annotated[str, StringConstraints(max_length=120)]] = Field(
        default_factory=list, max_length=20
    )


class PlanIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    monthly_fee_poisha: int = Field(ge=0, le=100_000_000)
    commission_bps: int = Field(ge=0, le=10_000)
    product_limit: int | None = Field(default=None, ge=1, le=1_000_000)
    features: PlanFeatures = Field(default_factory=PlanFeatures)
    sort_order: int = Field(default=0, ge=0, le=1000)
    is_active: bool = True


class PlanOut(BaseModel):
    id: uuid.UUID
    name: str
    monthly_fee_poisha: int
    monthly_fee_display: str
    commission_bps: int
    product_limit: int | None
    features: PlanFeatures
    sort_order: int
    is_active: bool


class MyPlansOut(BaseModel):
    plans: list[PlanOut]
    current_plan_id: uuid.UUID | None
    current_ends_at: datetime | None
    # The commission the shop pays now: its own rate, else the plan's, else the default.
    commission_bps: int


class SubscriptionPeriod(BaseModel):
    subscription_id: uuid.UUID
    plan_id: uuid.UUID
    plan_name: str
    monthly_fee_poisha: int
    starts_at: datetime
    ends_at: datetime
    # The start of the month this charge is for.
    period_starts_at: datetime


class PayoutTarget(BaseModel):
    """The verified account a payout is sent to, with the full number."""

    type: str
    account_name: str
    account_number: str
    bank_name: str | None
    branch: str | None
    routing_number: str | None


class AdminShopRow(BaseModel):
    id: uuid.UUID
    slug: str
    shop_name: str
    status: str
    phone: str | None
    district: str | None
    created_at: datetime


class AdminKycOut(BaseModel):
    status: str
    nid_number: str | None
    trade_licence_number: str | None
    tin: str | None
    notes: str | None
    reviewed_at: datetime | None
    # Signed links that work for 5 minutes; None when the file was not sent.
    nid_front_url: str | None
    nid_back_url: str | None
    trade_licence_url: str | None


class AdminPayoutAccountOut(PayoutTarget):
    id: uuid.UUID
    is_default: bool
    verified: bool


class AdminShopDetail(AdminShopRow):
    description: str
    email: str | None
    rejection_reason: str | None
    owner_name: str | None
    owner_phone: str | None
    pickup_name: str | None
    pickup_phone: str | None
    pickup_district: str | None
    pickup_area: str | None
    pickup_address: str | None
    # The shop's own rate (None: from the plan or the default) and what applies now.
    commission_bps: int | None
    effective_commission_bps: int
    plan_name: str | None
    kyc: AdminKycOut | None
    payout_accounts: list[AdminPayoutAccountOut]


class CommissionIn(BaseModel):
    commission_bps: int | None = Field(ge=0, le=10_000)


class ReasonIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ShopStats(BaseModel):
    orders_count: int
    ships_in_48h_pct: int
    return_rate_pct: int
