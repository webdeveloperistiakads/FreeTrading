"""Pydantic request and response models for sellers.

Phase: 3
"""

import uuid

from pydantic import BaseModel, ConfigDict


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
