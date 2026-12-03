"""The SMS log, for admins.

Phase: 9
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.notifications.dependencies import get_sms_log_reader
from app.modules.notifications.schemas import SmsMessageOut, SmsStatus, SmsSummary
from app.modules.notifications.service import NotificationsService

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.

Notices = Annotated[NotificationsService, Depends(get_sms_log_reader)]


@router.get(
    "/sms-messages",
    response_model=CursorPage[SmsMessageOut],
    summary="Texts we sent or tried to send, newest first (numbers masked)",
)
async def sms_messages(
    staff: Annotated[Staff, may("sms")],
    service: Notices,
    status: SmsStatus | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[SmsMessageOut]:
    return await service.sms_page(status, cursor, limit)


@router.get(
    "/sms-messages/summary",
    response_model=SmsSummary,
    summary="Failed texts in the last 15 minutes (the 5 percent alert)",
)
async def sms_summary(staff: Annotated[Staff, may("sms")], service: Notices) -> SmsSummary:
    return await service.sms_summary()
