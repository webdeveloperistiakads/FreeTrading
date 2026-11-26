"""Business rules for sellers; the only place other modules may call.

Phase: 3 (shop cards), 5 (the rest)
"""

import uuid
from typing import Any

from app.core.storage_urls import public_url
from app.modules.sellers.models import Seller
from app.modules.sellers.repository import SellersRepository
from app.modules.sellers.schemas import SellerSummary


def _initials(name: str) -> str:
    words = [w for w in name.split() if w]
    return "".join(w[0] for w in words[:2]).upper() or "?"


class SellersService:
    """The only file other modules may import from this module."""

    def __init__(self, repo: SellersRepository) -> None:
        self.repo = repo

    @staticmethod
    def _summary(row: Seller) -> SellerSummary:
        return SellerSummary(
            id=row.id,
            slug=row.slug,
            name=row.name,
            initials=_initials(row.name),
            verified=row.verified,
            rating_avg=float(row.rating_avg),
            positive_pct=row.positive_pct,
            ships_in_48h_pct=row.ships_in_48h_pct,
            return_rate_pct=row.return_rate_pct,
            district=row.district,
            logo_url=public_url(row.logo_key),
        )

    async def get_summaries(self, ids: list[uuid.UUID]) -> dict[uuid.UUID, SellerSummary]:
        return {row.id: self._summary(row) for row in await self.repo.get_many(ids)}

    async def get_summary(self, seller_id: uuid.UUID) -> SellerSummary | None:
        return (await self.get_summaries([seller_id])).get(seller_id)

    async def inactive_seller_ids(self) -> list[uuid.UUID]:
        """Products of these shops never show in public lists."""
        return await self.repo.inactive_ids()

    async def upsert_seller(self, slug: str, values: dict[str, Any]) -> uuid.UUID:
        """Create or update a shop by slug (used by the seed script and, later, onboarding)."""
        return (await self.repo.upsert(slug, values)).id

    async def id_for_slug(self, slug: str) -> uuid.UUID | None:
        row = await self.repo.get_by_slug(slug)
        return row.id if row else None
