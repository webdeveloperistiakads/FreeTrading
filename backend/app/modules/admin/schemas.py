"""Pydantic request and response models for admin.

Phase: 6
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.core.staff_permissions import Level, StaffRole


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Staff(BaseModel):
    """The member of staff doing something, for the audit log. `role` is the old role column
    value; `staff_role` is the role of the permission model."""

    user_id: uuid.UUID
    role: str
    ip: str | None = None
    staff_role: str | None = None


@dataclass(frozen=True)
class StaffAccess:
    """What one member of staff may do. Worked out anew for every request."""

    user_id: uuid.UUID
    staff_id: uuid.UUID | None
    role: StaffRole
    status: str
    permissions: dict[str, Level]
    must_set_up_2fa: bool

    def allows(self, key: str, level: Level) -> bool:
        return self.permissions.get(key, 0) >= level


class NavItemOut(BaseModel):
    group: str
    id: str
    label: str


class StaffMeOut(BaseModel):
    id: uuid.UUID
    name: str
    role: StaffRole
    status: str
    owner: bool
    two_factor: bool
    must_set_up_2fa: bool
    permissions: dict[str, str]
    nav: list[NavItemOut]
    # somebody else changed the private link since this session began: show a notice
    link_changed_at: datetime | None = None


class AuditLogOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    actor_user_id: uuid.UUID | None
    actor_role: str | None
    action: str
    entity_type: str
    entity_id: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    ip: str | None
    actor_name: str | None = None
    reason: str | None = None
    ip_area: str | None = None
    device: str | None = None


class TopRow(BaseModel):
    name: str
    sales_poisha: int
    sales_display: str


class ReportSummary(BaseModel):
    since: date
    until: date
    orders: int
    # The totals of the orders placed in the period, without cancelled ones.
    gmv_poisha: int
    gmv_display: str
    # Commission written to the ledger in the period (on delivery).
    commission_poisha: int
    commission_display: str
    parcels: int
    parcels_by_status: dict[str, int]
    # Percent of all parcels of the period's orders.
    delivered_rate: float
    cancelled_rate: float
    top_categories: list[TopRow]
    top_sellers: list[TopRow]
