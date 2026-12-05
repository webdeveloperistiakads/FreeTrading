"""Admin: footer pages, banners and home page sections. Admins only.

Phase: 6
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Response

from app.api.deps import may
from app.modules.admin.schemas import Staff
from app.modules.content.dependencies import ContentAdmin
from app.modules.content.schemas import (
    BannerAdminOut,
    BannerIn,
    PageEditIn,
    PageOut,
    PageSummary,
    SectionAdminOut,
    SectionIn,
)

router = APIRouter()

# Endpoints only read the request, call the service and return a schema.


@router.get("/pages", response_model=list[PageSummary], summary="The editable pages")
async def pages(staff: Annotated[Staff, may("growth")], service: ContentAdmin) -> list[PageSummary]:
    return await service.pages()


# page names can contain a slash (seller/login)
@router.get("/pages/{slug:path}", response_model=PageOut, summary="One page's text")
async def page(slug: str, staff: Annotated[Staff, may("growth")], service: ContentAdmin) -> PageOut:
    return await service.page(slug)


@router.put("/pages/{slug:path}", response_model=PageOut, summary="Change a page's text")
async def save_page(
    slug: str,
    body: PageEditIn,
    staff: Annotated[Staff, may("growth", "edit")],
    service: ContentAdmin,
) -> PageOut:
    return await service.save_page(slug, body, staff)


@router.get("/banners", response_model=list[BannerAdminOut], summary="Banners")
async def banners(
    staff: Annotated[Staff, may("growth")], service: ContentAdmin
) -> list[BannerAdminOut]:
    return await service.banners()


@router.post("/banners", response_model=BannerAdminOut, status_code=201, summary="Add a banner")
async def add_banner(
    body: BannerIn, staff: Annotated[Staff, may("growth", "edit")], service: ContentAdmin
) -> BannerAdminOut:
    return await service.save_banner(body, staff)


@router.put("/banners/{banner_id}", response_model=BannerAdminOut, summary="Change a banner")
async def change_banner(
    banner_id: uuid.UUID,
    body: BannerIn,
    staff: Annotated[Staff, may("growth", "edit")],
    service: ContentAdmin,
) -> BannerAdminOut:
    return await service.save_banner(body, staff, banner_id)


@router.delete("/banners/{banner_id}", status_code=204, summary="Remove a banner")
async def remove_banner(
    banner_id: uuid.UUID, staff: Annotated[Staff, may("growth", "edit")], service: ContentAdmin
) -> Response:
    await service.remove_banner(banner_id, staff)
    return Response(status_code=204)


@router.get("/home-sections", response_model=list[SectionAdminOut], summary="Home page sections")
async def sections(
    staff: Annotated[Staff, may("growth")], service: ContentAdmin
) -> list[SectionAdminOut]:
    return await service.sections()


@router.post(
    "/home-sections", response_model=SectionAdminOut, status_code=201, summary="Add a section"
)
async def add_section(
    body: SectionIn, staff: Annotated[Staff, may("growth", "edit")], service: ContentAdmin
) -> SectionAdminOut:
    return await service.save_section(body, staff)


@router.put(
    "/home-sections/{section_id}", response_model=SectionAdminOut, summary="Change a section"
)
async def change_section(
    section_id: uuid.UUID,
    body: SectionIn,
    staff: Annotated[Staff, may("growth", "edit")],
    service: ContentAdmin,
) -> SectionAdminOut:
    return await service.save_section(body, staff, section_id)


@router.delete("/home-sections/{section_id}", status_code=204, summary="Remove a section")
async def remove_section(
    section_id: uuid.UUID, staff: Annotated[Staff, may("growth", "edit")], service: ContentAdmin
) -> Response:
    await service.remove_section(section_id, staff)
    return Response(status_code=204)
