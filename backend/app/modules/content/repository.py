"""All database queries for content.

Phase: 3
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content.models import Banner, HomeSection, Page


class ContentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_page(self, slug: str) -> Page | None:
        return (
            await self.session.execute(select(Page).where(Page.slug == slug))
        ).scalar_one_or_none()

    async def upsert_page(self, slug: str, title: str, body: dict[str, Any]) -> Page:
        page = await self.get_page(slug)
        if page is None:
            page = Page(slug=slug, title=title, body=body)
            self.session.add(page)
        page.title, page.body = title, body
        await self.session.flush()
        return page

    async def banners(self, placement: str, now: datetime) -> list[Banner]:
        query = (
            select(Banner)
            .where(
                Banner.placement == placement,
                Banner.is_active.is_(True),
                Banner.deleted_at.is_(None),
                or_(Banner.starts_at.is_(None), Banner.starts_at <= now),
                or_(Banner.ends_at.is_(None), Banner.ends_at > now),
            )
            .order_by(Banner.sort_order, Banner.created_at)
        )
        return list((await self.session.execute(query)).scalars())

    async def replace_banners(self, placement: str, banners: list[Banner]) -> None:
        await self.session.execute(delete(Banner).where(Banner.placement == placement))
        self.session.add_all(banners)
        await self.session.flush()

    async def sections(self) -> list[HomeSection]:
        query = (
            select(HomeSection)
            .where(HomeSection.is_active.is_(True), HomeSection.deleted_at.is_(None))
            .order_by(HomeSection.sort_order)
        )
        return list((await self.session.execute(query)).scalars())

    async def replace_sections(self, sections: list[HomeSection]) -> None:
        await self.session.execute(delete(HomeSection))
        self.session.add_all(sections)
        await self.session.flush()

    # ------------------------------------------------------------------ admin
    async def all_pages(self) -> list[Page]:
        return list((await self.session.execute(select(Page).order_by(Page.slug))).scalars())

    async def all_banners(self) -> list[Banner]:
        query = (
            select(Banner)
            .where(Banner.deleted_at.is_(None))
            .order_by(Banner.placement, Banner.sort_order, Banner.created_at)
        )
        return list((await self.session.execute(query)).scalars())

    async def banner(self, banner_id: uuid.UUID) -> Banner | None:
        row = await self.session.get(Banner, banner_id)
        return row if row is not None and row.deleted_at is None else None

    async def all_sections(self) -> list[HomeSection]:
        query = (
            select(HomeSection)
            .where(HomeSection.deleted_at.is_(None))
            .order_by(HomeSection.sort_order, HomeSection.created_at)
        )
        return list((await self.session.execute(query)).scalars())

    async def section(self, section_id: uuid.UUID) -> HomeSection | None:
        row = await self.session.get(HomeSection, section_id)
        return row if row is not None and row.deleted_at is None else None

    async def add_row(self, row: Banner | HomeSection) -> None:
        self.session.add(row)
        await self.session.flush()
