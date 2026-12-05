"""What an admin does with the catalog: product moderation, categories and brands.

Phase: 6

Every change writes an audit row.
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core import events
from app.core.money import format_tk
from app.core.pagination import CursorPage, decode_keyset, encode_keyset
from app.core.storage_urls import public_url
from app.modules.admin.schemas import Staff
from app.modules.admin.service import AdminService
from app.modules.catalog.exceptions import (
    BrandInUse,
    BrandNotFound,
    CategoryInUse,
    CategoryNotFound,
    InvalidParent,
    ProductNotFound,
    SlugTaken,
)
from app.modules.catalog.models import Brand, Category
from app.modules.catalog.repository import CatalogRepository
from app.modules.catalog.schemas import (
    AdminProductRow,
    BrandAdminIn,
    BrandAdminOut,
    CategoryAdminIn,
    CategoryAdminOut,
)
from app.modules.catalog.seller_schemas import SellerProductOut
from app.modules.catalog.seller_service import SellerCatalogService
from app.modules.catalog.service import PRODUCT_CHANGED, CatalogService
from app.modules.sellers.service import SellerAccountsService, SellersService


class CatalogAdminService:
    def __init__(
        self,
        repo: CatalogRepository,
        catalog: CatalogService,
        seller_view: SellerCatalogService,
        sellers: SellersService,
        accounts: SellerAccountsService,
        admin: AdminService,
    ) -> None:
        self.repo = repo
        self.catalog = catalog
        self.seller_view = seller_view
        self.sellers = sellers
        self.accounts = accounts
        self.admin = admin

    # ------------------------------------------------------------------ products
    async def products(
        self, status: str | None, search: str | None, cursor: str | None, limit: int
    ) -> CursorPage[AdminProductRow]:
        after = None
        if cursor:
            value, last_id = decode_keyset(cursor)
            after = (datetime.fromisoformat(value), uuid.UUID(last_id))
        rows = await self.repo.moderation_page(
            status, (search or "").strip() or None, after, limit + 1
        )
        page = rows[:limit]
        shops = await self.sellers.contacts(list({p.seller_id for p in page}))
        images = await self.repo.images_for([p.id for p in page])
        first: dict[uuid.UUID, str] = {}
        for image in images:
            first.setdefault(image.product_id, image.key)
        more = len(rows) > limit
        return CursorPage(
            items=[
                AdminProductRow(
                    id=p.id,
                    name=p.name,
                    slug=p.slug,
                    status=p.status,
                    seller_id=p.seller_id,
                    shop_name=shops[p.seller_id].shop_name if p.seller_id in shops else "",
                    price_poisha=p.min_price_poisha,
                    price_display=format_tk(p.min_price_poisha),
                    image_url=public_url(first.get(p.id)),
                    updated_at=p.updated_at,
                )
                for p in page
            ],
            next_cursor=encode_keyset(page[-1].updated_at.isoformat(), str(page[-1].id))
            if more
            else None,
        )

    async def product(self, product_id: uuid.UUID) -> SellerProductOut:
        row = await self.repo.get_by_id(product_id)
        if row is None:
            raise ProductNotFound(product_id)
        return await self.seller_view.detail_of(row)

    async def decide(
        self, product_id: uuid.UUID, status: str, staff: Staff, reason: str | None = None
    ) -> SellerProductOut:
        """status: active (approve), rejected or archived."""
        row = await self.repo.get_by_id(product_id)
        if row is None:
            raise ProductNotFound(product_id)
        before = row.status
        if status == "active" and before != "pending_review":
            # approving is for the queue; nothing else is put on sale from here
            self.catalog.refuse_move(before, status)
        await self.catalog.set_status(product_id, status, reason)
        await self._audit(
            staff,
            f"product.{status}",
            "product",
            product_id,
            before={"status": before},
            after={"status": status, "reason": reason},
        )
        words = {
            "active": "is approved and on sale",
            "rejected": f"was not approved: {reason}",
            "archived": "was taken off sale by Freya",
        }
        await self.accounts.notify_in_app(
            row.seller_id, "seller_product_review", f"Your product {row.name} {words[status]}."
        )
        return await self.product(product_id)

    # ------------------------------------------------------------------ categories
    async def categories(self) -> list[CategoryAdminOut]:
        counts = await self.repo.products_per("category")
        return [
            self._category_out(c, counts.get(c.id, 0))
            for c in await self.repo.all_categories(only_active=False)
        ]

    @staticmethod
    def _category_out(row: Category, count: int) -> CategoryAdminOut:
        return CategoryAdminOut(
            id=row.id,
            name=row.name,
            slug=row.slug,
            parent_id=row.parent_id,
            icon_key=row.icon_key,
            image_key=row.image_key,
            tint=row.tint,
            show_in_nav=row.show_in_nav,
            sort_order=row.sort_order,
            is_active=row.is_active,
            product_count=count,
        )

    async def _check_parent(self, category_id: uuid.UUID | None, parent_id: uuid.UUID) -> None:
        """The parent exists, and the category does not end up inside itself."""
        seen: set[uuid.UUID] = set()
        current: uuid.UUID | None = parent_id
        while current is not None:
            if current == category_id or current in seen:
                raise InvalidParent
            seen.add(current)
            row = await self.repo.category(current)
            if row is None:
                raise CategoryNotFound(str(current))
            current = row.parent_id

    async def save_category(
        self, data: CategoryAdminIn, staff: Staff, category_id: uuid.UUID | None = None
    ) -> CategoryAdminOut:
        row = await self.repo.category(category_id) if category_id else None
        if category_id and row is None:
            raise CategoryNotFound(str(category_id))
        other = await self.repo.category_with_slug(data.slug)
        if other is not None and (row is None or other.id != row.id):
            raise SlugTaken(data.slug)
        if data.parent_id is not None:
            await self._check_parent(category_id, data.parent_id)
        values: dict[str, Any] = data.model_dump()
        before = self._category_out(row, 0).model_dump(mode="json") if row else None
        if row is None:
            row = Category(**values)
            await self.repo.add_row(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
            await self.repo.session.flush()
        counts = await self.repo.products_per("category")
        out = self._category_out(row, counts.get(row.id, 0))
        await self._audit(
            staff,
            "category.change" if before else "category.add",
            "category",
            row.id,
            before=before,
            after=out.model_dump(mode="json"),
        )
        await events.publish(PRODUCT_CHANGED, {"product_id": ""})  # forget cached pages
        return out

    async def remove_category(self, category_id: uuid.UUID, staff: Staff) -> None:
        """Hidden, never erased. Refused while it still has products or open sub categories."""
        row = await self.repo.category(category_id)
        if row is None:
            raise CategoryNotFound(str(category_id))
        children = [
            c
            for c in await self.repo.all_categories(only_active=True)
            if c.parent_id == category_id
        ]
        if children or (await self.repo.products_per("category")).get(category_id):
            raise CategoryInUse
        row.is_active, row.show_in_nav = False, False
        await self.repo.session.flush()
        await self._audit(staff, "category.remove", "category", row.id, after={"is_active": False})
        await events.publish(PRODUCT_CHANGED, {"product_id": ""})

    # ------------------------------------------------------------------ brands
    async def brands(self) -> list[BrandAdminOut]:
        counts = await self.repo.products_per("brand")
        return [self._brand_out(b, counts.get(b.id, 0)) for b in await self.repo.all_brands()]

    @staticmethod
    def _brand_out(row: Brand, count: int) -> BrandAdminOut:
        return BrandAdminOut(
            id=row.id, name=row.name, slug=row.slug, logo_key=row.logo_key, product_count=count
        )

    async def save_brand(
        self, data: BrandAdminIn, staff: Staff, brand_id: uuid.UUID | None = None
    ) -> BrandAdminOut:
        row = await self.repo.brand(brand_id) if brand_id else None
        if brand_id and row is None:
            raise BrandNotFound
        other = await self.repo.brand_with_slug(data.slug)
        if other is not None and (row is None or other.id != row.id):
            raise SlugTaken(data.slug)
        before = self._brand_out(row, 0).model_dump(mode="json") if row else None
        if row is None:
            row = Brand(**data.model_dump())
            await self.repo.add_row(row)
        else:
            row.name, row.slug, row.logo_key = data.name, data.slug, data.logo_key
            await self.repo.session.flush()
        counts = await self.repo.products_per("brand")
        out = self._brand_out(row, counts.get(row.id, 0))
        await self._audit(
            staff,
            "brand.change" if before else "brand.add",
            "brand",
            row.id,
            before=before,
            after=out.model_dump(mode="json"),
        )
        await events.publish(PRODUCT_CHANGED, {"product_id": ""})
        return out

    async def remove_brand(self, brand_id: uuid.UUID, staff: Staff) -> None:
        row = await self.repo.brand(brand_id)
        if row is None:
            raise BrandNotFound
        if (await self.repo.products_per("brand")).get(brand_id):
            raise BrandInUse
        row.deleted_at = datetime.now(UTC)
        await self.repo.session.flush()
        await self._audit(staff, "brand.remove", "brand", row.id, before={"name": row.name})
        await events.publish(PRODUCT_CHANGED, {"product_id": ""})

    async def _audit(
        self,
        staff: Staff,
        action: str,
        entity: str,
        entity_id: uuid.UUID,
        *,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
    ) -> None:
        await self.admin.record_audit(
            action=action,
            entity_type=entity,
            entity_id=str(entity_id),
            actor_user_id=staff.user_id,
            actor_role=staff.role,
            before=before,
            after=after,
            ip=staff.ip,
        )
