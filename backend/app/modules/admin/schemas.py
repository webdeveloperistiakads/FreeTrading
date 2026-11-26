"""Pydantic request and response models for admin.

Phase: 6
"""

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Staff(BaseModel):
    """The admin (or support) person doing something, for the audit log."""

    user_id: uuid.UUID
    role: str
    ip: str | None = None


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
