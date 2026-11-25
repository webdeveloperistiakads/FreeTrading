"""SQLAlchemy tables for locations: divisions, districts, upazilas.

Phase: 1
"""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint, false, true
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class Division(IdTimestampMixin, Base):
    __tablename__ = "divisions"

    name_en: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name_bn: Mapped[str] = mapped_column(String(80), nullable=False)
    bbs_code: Mapped[str | None] = mapped_column(String(16), unique=True)


class District(IdTimestampMixin, Base):
    __tablename__ = "districts"
    __table_args__ = (
        UniqueConstraint("division_id", "name_en", name="uq_districts_division_name"),
    )

    division_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("divisions.id"), nullable=False, index=True
    )
    name_en: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name_bn: Mapped[str] = mapped_column(String(80), nullable=False)
    bbs_code: Mapped[str | None] = mapped_column(String(16), unique=True)
    # Whole district counts as Inside Dhaka (edit scripts/data/inside_dhaka.json).
    is_inside_dhaka: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), index=True
    )


class Upazila(IdTimestampMixin, Base):
    __tablename__ = "upazilas"
    __table_args__ = (UniqueConstraint("district_id", "name_en", name="uq_upazilas_district_name"),)

    district_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("districts.id"), nullable=False, index=True
    )
    name_en: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name_bn: Mapped[str] = mapped_column(String(80), nullable=False)
    bbs_code: Mapped[str | None] = mapped_column(String(16), unique=True)
    is_inside_dhaka: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), index=True
    )


class Area(IdTimestampMixin, Base):
    """A neighbourhood (for example Uttara) under an upazila or a Dhaka city corporation."""

    __tablename__ = "areas"
    __table_args__ = (UniqueConstraint("upazila_id", "slug", name="uq_areas_upazila_slug"),)

    upazila_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("upazilas.id"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    is_inside_dhaka: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false(), index=True
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
