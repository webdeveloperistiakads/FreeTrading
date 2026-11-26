"""What an admin edits: footer pages, banners and home page sections.

Phase: 6

Every change writes an audit row and clears the cached pages.
"""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core import events
from app.core.storage_urls import public_url
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.content.exceptions import (
    BannerNotFound,
    InvalidContent,
    PageNotFound,
    SectionNotFound,
)
from app.modules.content.models import Banner, HomeSection
from app.modules.content.repository import ContentRepository
from app.modules.content.schemas import (
    BannerAdminOut,
    BannerIn,
    PageEditIn,
    PageOut,
    PageSummary,
    SectionAdminOut,
    SectionIn,
)
from app.modules.content.service import CONTENT_CHANGED

MAX_PAGE_BYTES = 200_000
MAX_BANNER_EXTRA_BYTES = 4_000


class ContentAdminService:
    def __init__(self, repo: ContentRepository, admin: AdminService) -> None:
        self.repo = repo
        self.admin = admin

    # ------------------------------------------------------------------ pages
    async def pages(self) -> list[PageSummary]:
        return [
            PageSummary(slug=p.slug, title=p.title, updated_at=p.updated_at)
            for p in await self.repo.all_pages()
        ]

    async def page(self, slug: str) -> PageOut:
        page = await self.repo.get_page(slug)
        if page is None:
            raise PageNotFound(slug)
        return PageOut(slug=page.slug, title=page.title, body=page.body, updated_at=page.updated_at)

    async def save_page(self, slug: str, data: PageEditIn, staff: Staff) -> PageOut:
        """Change the text of a page that exists. The shape of its body is kept: the site draws
        each page from the keys it already has."""
        page = await self.repo.get_page(slug)
        if page is None:
            raise PageNotFound(slug)
        if len(json.dumps(data.body)) > MAX_PAGE_BYTES:
            raise InvalidContent("The page text is too long.")
        missing = sorted(set(page.body) - set(data.body))
        if missing:
            raise InvalidContent(f"These parts of the page are missing: {', '.join(missing)}.")
        before = {"title": page.title, "body": page.body}
        page.title, page.body, page.updated_by = data.title, data.body, staff.user_id
        page.updated_at = datetime.now(UTC)
        await self.repo.session.flush()
        await self._changed(
            staff, "page.change", "page", slug, before=before, after=data.model_dump()
        )
        return await self.page(slug)

    # ------------------------------------------------------------------ banners
    @staticmethod
    def _banner(row: Banner) -> BannerAdminOut:
        return BannerAdminOut(
            id=row.id,
            placement=row.placement,
            title=row.title,
            subtitle=row.subtitle,
            link=row.link,
            image_key=row.image_key,
            image_url=public_url(row.image_key),
            extra=row.extra,
            starts_at=row.starts_at,
            ends_at=row.ends_at,
            sort_order=row.sort_order,
            is_active=row.is_active,
        )

    async def banners(self) -> list[BannerAdminOut]:
        return [self._banner(b) for b in await self.repo.all_banners()]

    async def save_banner(
        self, data: BannerIn, staff: Staff, banner_id: uuid.UUID | None = None
    ) -> BannerAdminOut:
        if data.starts_at and data.ends_at and data.ends_at <= data.starts_at:
            raise InvalidContent("The end must be after the start.")
        if len(json.dumps(data.extra)) > MAX_BANNER_EXTRA_BYTES:
            raise InvalidContent("The extra words of the banner are too long.")
        row = await self.repo.banner(banner_id) if banner_id else None
        if banner_id and row is None:
            raise BannerNotFound
        before = self._banner(row).model_dump(mode="json") if row else None
        if row is None:
            row = Banner(**data.model_dump())
            await self.repo.add_row(row)
        else:
            for key, value in data.model_dump().items():
                setattr(row, key, value)
            await self.repo.session.flush()
        out = self._banner(row)
        await self._changed(
            staff,
            "banner.change" if before else "banner.add",
            "banner",
            str(row.id),
            before=before,
            after=out.model_dump(mode="json"),
        )
        return out

    async def remove_banner(self, banner_id: uuid.UUID, staff: Staff) -> None:
        row = await self.repo.banner(banner_id)
        if row is None:
            raise BannerNotFound
        row.deleted_at = datetime.now(UTC)
        await self.repo.session.flush()
        await self._changed(
            staff, "banner.remove", "banner", str(row.id), before={"title": row.title}
        )

    # ------------------------------------------------------------------ home sections
    @staticmethod
    def _section(row: HomeSection) -> SectionAdminOut:
        return SectionAdminOut(
            id=row.id,
            type=row.type,
            title=row.title,
            category=row.config.get("category"),
            limit=int(row.config.get("limit", 12)),
            sort_order=row.sort_order,
            is_active=row.is_active,
        )

    async def sections(self) -> list[SectionAdminOut]:
        return [self._section(s) for s in await self.repo.all_sections()]

    async def save_section(
        self, data: SectionIn, staff: Staff, section_id: uuid.UUID | None = None
    ) -> SectionAdminOut:
        if data.type == "category" and not data.category:
            raise InvalidContent("Choose the category this section shows.")
        row = await self.repo.section(section_id) if section_id else None
        if section_id and row is None:
            raise SectionNotFound
        config: dict[str, Any] = {"limit": data.limit}
        if data.type == "category":
            config["category"] = data.category
        values: dict[str, Any] = {
            "type": data.type,
            "title": data.title,
            "config": config,
            "sort_order": data.sort_order,
            "is_active": data.is_active,
        }
        before = self._section(row).model_dump(mode="json") if row else None
        if row is None:
            row = HomeSection(**values)
            await self.repo.add_row(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
            await self.repo.session.flush()
        out = self._section(row)
        await self._changed(
            staff,
            "home_section.change" if before else "home_section.add",
            "home_section",
            str(row.id),
            before=before,
            after=out.model_dump(mode="json"),
        )
        return out

    async def remove_section(self, section_id: uuid.UUID, staff: Staff) -> None:
        row = await self.repo.section(section_id)
        if row is None:
            raise SectionNotFound
        row.deleted_at = datetime.now(UTC)
        await self.repo.session.flush()
        await self._changed(
            staff, "home_section.remove", "home_section", str(row.id), before={"title": row.title}
        )

    async def _changed(
        self,
        staff: Staff,
        action: str,
        entity: str,
        entity_id: str,
        *,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type=entity,
            entity_id=entity_id,
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
        await events.publish(CONTENT_CHANGED, {})
