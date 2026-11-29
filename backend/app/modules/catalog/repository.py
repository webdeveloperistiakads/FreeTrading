"""All database queries for catalog.

Phase: 3

A product is public when its status is active, it is not soft deleted, and its shop is active
(`exclude_seller_ids` carries the inactive shops, asked from the sellers module by the service).
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import ColumnElement, Select, any_, func, literal, select, tuple_, update
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.models import (
    Brand,
    Category,
    Product,
    ProductAttribute,
    ProductImage,
    ProductVariant,
    StockMovement,
)


@dataclass
class ProductFilters:
    category_ids: list[uuid.UUID] | None = None
    brand_slug: str | None = None
    min_price_poisha: int | None = None
    max_price_poisha: int | None = None
    min_rating: float | None = None
    seller_id: uuid.UUID | None = None
    is_medicine: bool | None = None
    exclude_seller_ids: list[uuid.UUID] = field(default_factory=list)
    ids: list[uuid.UUID] | None = None


# sort name -> (column, descending, how to read the cursor value back)
SORTS: dict[str, tuple[Any, bool, Callable[[str], Any]]] = {
    "popular": (Product.sold_count, True, int),
    "newest": (Product.created_at, True, datetime.fromisoformat),
    "price_asc": (Product.min_price_poisha, False, int),
    "price_desc": (Product.min_price_poisha, True, int),
    "rating": (Product.rating_avg, True, Decimal),
}


def sort_value(product: Product, sort: str) -> object:
    """The value of the sort column for this row (what goes into the next cursor)."""
    return {
        "popular": product.sold_count,
        "newest": product.created_at.isoformat(),
        "price_asc": product.min_price_poisha,
        "price_desc": product.min_price_poisha,
        "rating": str(product.rating_avg),
    }[sort]


class CatalogRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------ categories
    async def all_categories(self, *, only_active: bool = True) -> list[Category]:
        query = select(Category).order_by(Category.sort_order, Category.name)
        if only_active:
            query = query.where(Category.is_active.is_(True))
        return list((await self.session.execute(query)).scalars())

    async def get_category_by_slug(self, slug: str) -> Category | None:
        return (
            await self.session.execute(
                select(Category).where(Category.slug == slug, Category.is_active.is_(True))
            )
        ).scalar_one_or_none()

    async def categories_by_ids(self, ids: list[uuid.UUID]) -> list[Category]:
        if not ids:
            return []
        return list(
            (await self.session.execute(select(Category).where(Category.id.in_(ids)))).scalars()
        )

    async def upsert_category(self, slug: str, values: dict[str, object]) -> Category:
        row = (
            await self.session.execute(select(Category).where(Category.slug == slug))
        ).scalar_one_or_none()
        if row is None:
            row = Category(slug=slug, name=str(values["name"]))
            self.session.add(row)
        for key, value in values.items():
            setattr(row, key, value)
        await self.session.flush()
        return row

    async def product_counts_by_category(
        self, exclude_seller_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        query = (
            select(Product.category_id, func.count())
            .where(*self._public(exclude_seller_ids))
            .group_by(Product.category_id)
        )
        return {cid: n for cid, n in (await self.session.execute(query)).all()}

    async def match_categories(self, text: str, limit: int) -> list[Category]:
        query = (
            select(Category)
            .where(Category.is_active.is_(True), Category.name.ilike(f"%{text}%"))
            .order_by(Category.sort_order)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ brands
    async def all_brands(self) -> list[Brand]:
        query = select(Brand).where(Brand.deleted_at.is_(None)).order_by(Brand.name)
        return list((await self.session.execute(query)).scalars())

    async def brands_by_ids(self, ids: list[uuid.UUID]) -> list[Brand]:
        if not ids:
            return []
        return list((await self.session.execute(select(Brand).where(Brand.id.in_(ids)))).scalars())

    async def upsert_brand(self, slug: str, name: str, logo_key: str | None = None) -> Brand:
        row = (
            await self.session.execute(select(Brand).where(Brand.slug == slug))
        ).scalar_one_or_none()
        if row is None:
            row = Brand(slug=slug, name=name)
            self.session.add(row)
        row.name, row.logo_key = name, logo_key
        await self.session.flush()
        return row

    async def match_brands(self, text: str, limit: int) -> list[Brand]:
        query = select(Brand).where(Brand.name.ilike(f"%{text}%")).order_by(Brand.name).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def brand_counts(
        self, category_ids: list[uuid.UUID] | None, exclude_seller_ids: list[uuid.UUID]
    ) -> list[tuple[Brand, int]]:
        query = (
            select(Brand, func.count(Product.id))
            .join(Product, Product.brand_id == Brand.id)
            .where(*self._public(exclude_seller_ids))
            .group_by(Brand.id)
            .order_by(Brand.name)
        )
        if category_ids is not None:
            query = query.where(Product.category_id.in_(category_ids))
        return [(b, n) for b, n in (await self.session.execute(query)).all()]

    # ------------------------------------------------------------------ products: public reads
    @staticmethod
    def _public(exclude_seller_ids: list[uuid.UUID]) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [
            Product.status == "active",
            Product.deleted_at.is_(None),
        ]
        if exclude_seller_ids:
            conditions.append(Product.seller_id.notin_(exclude_seller_ids))
        return conditions

    def _filtered(self, filters: ProductFilters) -> Select[Product]:
        query = select(Product).where(*self._public(filters.exclude_seller_ids))
        if filters.category_ids is not None:
            query = query.where(Product.category_id.in_(filters.category_ids))
        if filters.brand_slug:
            query = query.join(Brand, Brand.id == Product.brand_id).where(
                Brand.slug == filters.brand_slug
            )
        if filters.min_price_poisha is not None:
            query = query.where(Product.min_price_poisha >= filters.min_price_poisha)
        if filters.max_price_poisha is not None:
            query = query.where(Product.min_price_poisha <= filters.max_price_poisha)
        if filters.min_rating is not None:
            query = query.where(Product.rating_avg >= filters.min_rating)
        if filters.seller_id is not None:
            query = query.where(Product.seller_id == filters.seller_id)
        if filters.is_medicine is not None:
            query = query.where(Product.is_medicine.is_(filters.is_medicine))
        if filters.ids is not None:
            query = query.where(Product.id.in_(filters.ids))
        return query

    async def list_products(
        self,
        filters: ProductFilters,
        sort: str,
        after: tuple[str, str] | None,
        limit: int,
    ) -> list[Product]:
        """One page, newest cursor first. Ask for limit + 1 rows to know whether there is a next page."""
        column, descending, parse = SORTS[sort]
        query = self._filtered(filters)
        if after is not None:
            value, last_id = parse(after[0]), uuid.UUID(after[1])
            pair = tuple_(column, Product.id)
            query = query.where(pair < (value, last_id) if descending else pair > (value, last_id))
        order = (
            (column.desc(), Product.id.desc()) if descending else (column.asc(), Product.id.asc())
        )
        return list((await self.session.execute(query.order_by(*order).limit(limit))).scalars())

    async def price_range(self, filters: ProductFilters) -> tuple[int, int]:
        base = self._filtered(filters).subquery()
        row = (
            await self.session.execute(
                select(func.min(base.c.min_price_poisha), func.max(base.c.min_price_poisha))
            )
        ).one()
        return int(row[0] or 0), int(row[1] or 0)

    async def get_public_by_slug(
        self, slug: str, exclude_seller_ids: list[uuid.UUID]
    ) -> Product | None:
        return (
            await self.session.execute(
                select(Product).where(Product.slug == slug, *self._public(exclude_seller_ids))
            )
        ).scalar_one_or_none()

    async def get_public_by_id(
        self, product_id: uuid.UUID, exclude_seller_ids: list[uuid.UUID]
    ) -> Product | None:
        return (
            await self.session.execute(
                select(Product).where(Product.id == product_id, *self._public(exclude_seller_ids))
            )
        ).scalar_one_or_none()

    async def get_by_id(self, product_id: uuid.UUID) -> Product | None:
        """Any status, not soft deleted. For shop and admin use."""
        return (
            await self.session.execute(
                select(Product).where(Product.id == product_id, Product.deleted_at.is_(None))
            )
        ).scalar_one_or_none()

    async def lock_product(self, product_id: uuid.UUID) -> Product | None:
        query = (
            select(Product)
            .where(Product.id == product_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(query)).scalar_one_or_none()

    async def products_after_id(self, after: uuid.UUID | None, limit: int) -> list[Product]:
        """Every product (any status), in id order, for the nightly search reindex."""
        query = select(Product).order_by(Product.id).limit(limit)
        if after is not None:
            query = query.where(Product.id > after)
        return list((await self.session.execute(query)).scalars())

    # ------------------------------------------------------------------ children of products
    async def variants_for(
        self, product_ids: list[uuid.UUID], *, only_active: bool = True
    ) -> list[ProductVariant]:
        if not product_ids:
            return []
        query = (
            select(ProductVariant)
            .where(ProductVariant.product_id.in_(product_ids))
            .order_by(ProductVariant.sort_order, ProductVariant.created_at, ProductVariant.sku)
        )
        if only_active:
            query = query.where(ProductVariant.is_active.is_(True))
        return list((await self.session.execute(query)).scalars())

    async def images_for(self, product_ids: list[uuid.UUID]) -> list[ProductImage]:
        if not product_ids:
            return []
        query = (
            select(ProductImage)
            .where(ProductImage.product_id.in_(product_ids))
            .order_by(ProductImage.sort_order, ProductImage.created_at)
        )
        return list((await self.session.execute(query)).scalars())

    async def attributes_for(self, product_id: uuid.UUID) -> list[ProductAttribute]:
        query = (
            select(ProductAttribute)
            .where(ProductAttribute.product_id == product_id)
            .order_by(ProductAttribute.sort_order)
        )
        return list((await self.session.execute(query)).scalars())

    async def related(
        self, product: Product, exclude_seller_ids: list[uuid.UUID], limit: int
    ) -> list[Product]:
        query = (
            select(Product)
            .where(
                Product.category_id == product.category_id,
                Product.id != product.id,
                *self._public(exclude_seller_ids),
            )
            .order_by(Product.sold_count.desc(), Product.id)
            .limit(limit)
        )
        return list((await self.session.execute(query)).scalars())

    async def variants_by_ids(self, ids: list[uuid.UUID]) -> list[ProductVariant]:
        if not ids:
            return []
        return list(
            (
                await self.session.execute(select(ProductVariant).where(ProductVariant.id.in_(ids)))
            ).scalars()
        )

    # ------------------------------------------------------------------ writes
    async def add_product(self, product: Product) -> Product:
        self.session.add(product)
        await self.session.flush()
        return product

    async def add_variant(self, variant: ProductVariant) -> ProductVariant:
        self.session.add(variant)
        await self.session.flush()
        return variant

    async def add_image(self, image: ProductImage) -> ProductImage:
        self.session.add(image)
        await self.session.flush()
        return image

    async def add_attribute(self, attribute: ProductAttribute) -> None:
        self.session.add(attribute)
        await self.session.flush()

    async def replace_attributes(self, product_id: uuid.UUID, items: list[tuple[str, str]]) -> None:
        for old in await self.attributes_for(product_id):
            await self.session.delete(old)
        await self.session.flush()
        for order, (name, value) in enumerate(items):
            self.session.add(
                ProductAttribute(product_id=product_id, name=name, value=value, sort_order=order)
            )
        await self.session.flush()

    async def get_variant_by_sku(self, sku: str) -> ProductVariant | None:
        return (
            await self.session.execute(select(ProductVariant).where(ProductVariant.sku == sku))
        ).scalar_one_or_none()

    async def get_product_by_slug_any(self, slug: str) -> Product | None:
        return (
            await self.session.execute(select(Product).where(Product.slug == slug))
        ).scalar_one_or_none()

    async def lock_variant(self, variant_id: uuid.UUID) -> ProductVariant | None:
        """SELECT ... FOR UPDATE: nobody else changes this stock until the transaction ends."""
        return (
            await self.session.execute(
                select(ProductVariant)
                .where(ProductVariant.id == variant_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()

    async def available(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        """Pieces free to order right now. Takes no lock: only good enough to say no."""
        if not ids:
            return {}
        query = select(ProductVariant.id, ProductVariant.stock - ProductVariant.reserved).where(
            ProductVariant.id.in_(ids)
        )
        return {i: int(n) for i, n in (await self.session.execute(query)).all()}

    async def lock_variants(self, ids: list[uuid.UUID]) -> list[ProductVariant]:
        """FOR UPDATE, always in id order so two checkouts cannot deadlock each other.

        populate_existing: rows already loaded in this session are read again after the lock."""
        if not ids:
            return []
        result = await self.session.execute(
            select(ProductVariant)
            .where(ProductVariant.id.in_(ids))
            .order_by(ProductVariant.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return list(result.scalars())

    async def products_by_ids_any(self, ids: list[uuid.UUID]) -> list[Product]:
        """Any status, soft deleted included (the caller decides what is sellable)."""
        if not ids:
            return []
        result = await self.session.execute(
            select(Product).where(Product.id.in_(ids)).execution_options(populate_existing=True)
        )
        return list(result.scalars())

    async def add_sold(self, product_id: uuid.UUID, qty: int) -> None:
        await self.session.execute(
            update(Product)
            .where(Product.id == product_id)
            .values(sold_count=Product.sold_count + qty)
        )

    async def add_stock_movement(self, movement: StockMovement) -> None:
        self.session.add(movement)
        await self.session.flush()

    async def refresh_price_summary(self, product_id: uuid.UUID) -> None:
        """Keep products.min_price_poisha (and the compare-at price of that variant) in step with the variants."""
        cheapest = (
            await self.session.execute(
                select(ProductVariant.price_poisha, ProductVariant.compare_at_price_poisha)
                .where(ProductVariant.product_id == product_id, ProductVariant.is_active.is_(True))
                .order_by(ProductVariant.price_poisha)
                .limit(1)
            )
        ).first()
        price, compare = (cheapest[0], cheapest[1]) if cheapest else (0, None)
        await self.session.execute(
            update(Product)
            .where(Product.id == product_id)
            .values(
                min_price_poisha=price,
                compare_at_price_poisha=compare,
                updated_at=datetime.now(UTC),
            )
        )
        await self.session.flush()
        await self.session.refresh(await self.session.get_one(Product, product_id))

    async def count_products(self) -> int:
        return int(
            (await self.session.execute(select(func.count()).select_from(Product))).scalar_one()
        )

    # ------------------------------------------------------------------ one shop's own rows
    async def seller_products(
        self,
        seller_id: uuid.UUID,
        status: str | None,
        after: tuple[str, str] | None,
        limit: int,
    ) -> list[Product]:
        """Newest first. The shop filter is part of the query itself."""
        query = select(Product).where(Product.seller_id == seller_id, Product.deleted_at.is_(None))
        if status:
            query = query.where(Product.status == status)
        if after is not None:
            pair = (datetime.fromisoformat(after[0]), uuid.UUID(after[1]))
            query = query.where(tuple_(Product.created_at, Product.id) < pair)
        query = query.order_by(Product.created_at.desc(), Product.id.desc()).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def seller_product(self, seller_id: uuid.UUID, product_id: uuid.UUID) -> Product | None:
        return (
            await self.session.execute(
                select(Product).where(
                    Product.id == product_id,
                    Product.seller_id == seller_id,
                    Product.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()

    def _seller_stock(self, seller_id: uuid.UUID) -> list[ColumnElement[bool]]:
        return [
            Product.seller_id == seller_id,
            Product.deleted_at.is_(None),
            ProductVariant.is_active.is_(True),
        ]

    async def seller_inventory(
        self, seller_id: uuid.UUID, after: tuple[int, uuid.UUID] | None, limit: int
    ) -> list[tuple[ProductVariant, Product]]:
        """The fewest available units first."""
        available = ProductVariant.stock - ProductVariant.reserved
        query = (
            select(ProductVariant, Product)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(*self._seller_stock(seller_id))
        )
        if after is not None:
            query = query.where(tuple_(available, ProductVariant.id) > after)
        query = query.order_by(available.asc(), ProductVariant.id.asc()).limit(limit)
        return [(row[0], row[1]) for row in (await self.session.execute(query)).all()]

    async def seller_product_count(self, seller_id: uuid.UUID) -> int:
        query = select(func.count()).where(
            Product.seller_id == seller_id, Product.deleted_at.is_(None)
        )
        return int((await self.session.execute(query)).scalar_one())

    async def low_stock_count(self, seller_id: uuid.UUID, threshold: int) -> int:
        query = (
            select(func.count())
            .select_from(ProductVariant)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(
                *self._seller_stock(seller_id),
                ProductVariant.stock - ProductVariant.reserved <= threshold,
            )
        )
        return int((await self.session.execute(query)).scalar_one())

    async def seller_variant_for_update(
        self, seller_id: uuid.UUID, variant_id: uuid.UUID
    ) -> tuple[ProductVariant, Product] | None:
        row = (
            await self.session.execute(
                select(ProductVariant, Product)
                .join(Product, Product.id == ProductVariant.product_id)
                .where(
                    ProductVariant.id == variant_id,
                    Product.seller_id == seller_id,
                    Product.deleted_at.is_(None),
                )
                .with_for_update(of=ProductVariant)
                .execution_options(populate_existing=True)
            )
        ).first()
        return None if row is None else (row[0], row[1])

    # ------------------------------------------------------------------ admin
    async def category(self, category_id: uuid.UUID) -> Category | None:
        return await self.session.get(Category, category_id)

    async def category_with_slug(self, slug: str) -> Category | None:
        query = select(Category).where(Category.slug == slug)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def brand(self, brand_id: uuid.UUID) -> Brand | None:
        query = select(Brand).where(Brand.id == brand_id, Brand.deleted_at.is_(None))
        return (await self.session.execute(query)).scalar_one_or_none()

    async def brand_with_slug(self, slug: str) -> Brand | None:
        query = select(Brand).where(Brand.slug == slug)
        return (await self.session.execute(query)).scalar_one_or_none()

    async def add_row(self, row: Category | Brand) -> None:
        self.session.add(row)
        await self.session.flush()

    async def products_per(self, column: str) -> dict[uuid.UUID, int]:
        """How many products (not removed) each category or brand has."""
        key = Product.category_id if column == "category" else Product.brand_id
        query = select(key, func.count()).where(Product.deleted_at.is_(None)).group_by(key)
        return {i: int(n) for i, n in (await self.session.execute(query)).all() if i}

    async def moderation_page(
        self,
        status: str | None,
        search: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Product]:
        """Waiting longest first."""
        query = select(Product).where(Product.deleted_at.is_(None))
        if status:
            query = query.where(Product.status == status)
        if search:
            query = query.where(Product.name.ilike(f"%{search}%"))
        if after:
            query = query.where(tuple_(Product.updated_at, Product.id) > tuple_(*after))
        query = query.order_by(Product.updated_at, Product.id).limit(limit)
        return list((await self.session.execute(query)).scalars())

    async def variant_category_ids(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
        if not ids:
            return {}
        query = (
            select(ProductVariant.id, Product.category_id)
            .join(Product, Product.id == ProductVariant.product_id)
            # one array, not one argument per id: a long report passes more ids than the
            # 32,767 arguments a statement may have
            .where(ProductVariant.id == any_(literal(ids, ARRAY(UUID(as_uuid=True)))))
        )
        return {v: c for v, c in (await self.session.execute(query)).all()}
