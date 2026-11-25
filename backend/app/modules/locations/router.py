"""HTTP endpoints only for locations: read request, call service, return schema.

Phase: 1
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.core.pagination import CursorPage
from app.modules.locations.dependencies import get_locations_service
from app.modules.locations.schemas import AreaOut, DistrictOut, DivisionOut, UpazilaOut
from app.modules.locations.service import CACHE_TTL_SECONDS, LocationsService

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.
# No database code here. All three are public. The lists are small reference data, so the
# whole list comes back in one page (next_cursor is always null) and browsers may cache it.

Service = Annotated[LocationsService, Depends(get_locations_service)]


def _cacheable(response: Response) -> None:
    response.headers["Cache-Control"] = f"public, max-age={CACHE_TTL_SECONDS}"


@router.get("/divisions", response_model=CursorPage[DivisionOut], summary="List the 8 divisions")
async def list_divisions(response: Response, service: Service) -> CursorPage[DivisionOut]:
    _cacheable(response)
    return CursorPage(items=await service.list_divisions())


@router.get("/districts", response_model=CursorPage[DistrictOut], summary="List districts")
async def list_districts(
    response: Response,
    service: Service,
    division_id: Annotated[uuid.UUID | None, Query(description="Only this division")] = None,
) -> CursorPage[DistrictOut]:
    _cacheable(response)
    return CursorPage(items=await service.list_districts(division_id))


@router.get(
    "/upazilas", response_model=CursorPage[UpazilaOut], summary="List upazilas of a district"
)
async def list_upazilas(
    response: Response,
    service: Service,
    district_id: Annotated[uuid.UUID, Query(description="The district")],
) -> CursorPage[UpazilaOut]:
    _cacheable(response)
    return CursorPage(items=await service.list_upazilas(district_id))


@router.get(
    "/areas",
    response_model=CursorPage[AreaOut],
    summary="List neighbourhoods (for example Uttara) of an upazila or Dhaka city corporation",
)
async def list_areas(
    response: Response,
    service: Service,
    upazila_id: Annotated[
        uuid.UUID | None, Query(description="Only the areas under this upazila / city corporation")
    ] = None,
) -> CursorPage[AreaOut]:
    _cacheable(response)
    return CursorPage(items=await service.list_areas(upazila_id))
