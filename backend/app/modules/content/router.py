"""HTTP endpoints only for content: read request, call service, return schema.

Phase: 3

All public (no login). Cached 60 seconds.
"""

from fastapi import APIRouter, Response

from app.core.errors import AppError
from app.modules.content.dependencies import ContentSvc
from app.modules.content.schemas import FlashSaleCurrent, HomeOut, PageOut, SiteInfoOut

router = APIRouter()

# Endpoints only read the request, call the service and return a schema. No database code here.


def _public(response: Response) -> None:
    response.headers["Cache-Control"] = "public, max-age=60"


@router.get(
    "/home", response_model=HomeOut, summary="Everything the home page needs, in one answer"
)
async def home(response: Response, service: ContentSvc) -> HomeOut:
    _public(response)
    return await service.home()


@router.get("/site-info", response_model=SiteInfoOut, summary="Company name, contacts and VAT")
async def site_info(response: Response, service: ContentSvc) -> SiteInfoOut:
    _public(response)
    return await service.site_info()


@router.get(
    "/pages/{slug:path}", response_model=PageOut, summary="A footer page (help, returns, terms ...)"
)
async def get_page(slug: str, response: Response, service: ContentSvc) -> PageOut:
    _public(response)
    return await service.get_page(slug)


@router.get(
    "/flash-sales/current",
    response_model=FlashSaleCurrent,
    summary="The flash sale that is running now",
)
async def current_flash_sale(response: Response, service: ContentSvc) -> FlashSaleCurrent:
    _public(response)
    sale = await service.current_flash_sale()
    if sale is None:
        raise AppError("no_flash_sale", "There is no flash sale right now.", 404)
    return sale
