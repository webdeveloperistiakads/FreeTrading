"""Pydantic request and response models for notifications.

Phase: 4
"""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

SmsStatus = Literal["queued", "sent", "failed"]


class ModuleSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SmsMessageOut(ModuleSchema):
    id: uuid.UUID
    to_phone: str  # masked
    template: str
    parts: int
    provider: str
    status: SmsStatus
    provider_message_id: str | None
    error: str | None
    attempts: int
    created_at: datetime
    sent_at: datetime | None


class SmsSummary(BaseModel):
    window_minutes: int
    total: int
    failed: int
    failed_percent: float
    alert: bool  # more than 5 percent of the texts failed
