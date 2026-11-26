"""SQLAlchemy tables for content: pages, banners, home sections.

Phase: 3
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, true
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin

BANNER_PLACEMENTS = ("home_hero", "home_strip", "category_top")


class Page(IdTimestampMixin, Base):
    __tablename__ = "pages"

    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)  # blocks
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), index=True
    )


class Banner(IdTimestampMixin, Base):
    __tablename__ = "banners"
    __table_args__ = (
        CheckConstraint(
            "placement IN ('home_hero', 'home_strip', 'category_top')", name="placement"
        ),
    )

    placement: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    image_key: Mapped[str | None] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(500))
    # Extra words and buttons of a hero banner: pill, accent, copy, primary_cta, secondary_cta.
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class HomeSection(IdTimestampMixin, Base):
    __tablename__ = "home_sections"

    # best_sellers, new_arrivals, category (config.category = slug)
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
