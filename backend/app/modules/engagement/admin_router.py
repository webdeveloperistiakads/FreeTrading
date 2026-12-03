"""Admin endpoints for review moderation.

Phase: 7
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import may
from app.core.pagination import CursorPage
from app.modules.admin.schemas import Staff
from app.modules.engagement.dependencies import EngagementSvc
from app.modules.engagement.schemas import HideIn, StaffReviewOut

router = APIRouter()

Size = Annotated[int, Query(alias="limit", ge=1, le=100)]


@router.get("/reviews", response_model=CursorPage[StaffReviewOut], summary="All reviews")
async def reviews(
    staff: Annotated[Staff, may("reviews")],
    service: EngagementSvc,
    hidden: bool | None = None,
    cursor: str | None = None,
    size: Size = 20,
) -> CursorPage[StaffReviewOut]:
    return await service.staff_reviews(hidden, cursor, size)


@router.post("/reviews/{review_id}/hide", response_model=StaffReviewOut, summary="Hide a review")
async def hide(
    review_id: uuid.UUID,
    body: HideIn,
    staff: Annotated[Staff, may("reviews", "edit")],
    service: EngagementSvc,
) -> StaffReviewOut:
    return await service.set_hidden(review_id, staff, body.reason)


@router.post(
    "/reviews/{review_id}/show", response_model=StaffReviewOut, summary="Show a hidden review again"
)
async def show(
    review_id: uuid.UUID, staff: Annotated[Staff, may("reviews", "edit")], service: EngagementSvc
) -> StaffReviewOut:
    return await service.set_hidden(review_id, staff, None)
