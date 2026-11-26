"""SQLAlchemy tables for sellers.

Phase: 3 (the shop card that products point to), 5 (the rest: members, KYC, payouts)
"""

from sqlalchemy import Boolean, Integer, Numeric, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class Seller(IdTimestampMixin, Base):
    __tablename__ = "sellers"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    district: Mapped[str | None] = mapped_column(String(80))
    logo_key: Mapped[str | None] = mapped_column(String(255))
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=true(), index=True
    )
    rating_avg: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, server_default="0")
    positive_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    ships_in_48h_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    return_rate_pct: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
