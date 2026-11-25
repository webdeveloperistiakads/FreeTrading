"""SQLAlchemy tables for shipping: delivery zones.

Phase: 1
"""

from sqlalchemy import BigInteger, Boolean, CheckConstraint, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdTimestampMixin


class DeliveryZone(IdTimestampMixin, Base):
    __tablename__ = "delivery_zones"
    __table_args__ = (
        CheckConstraint("key IN ('inside_dhaka', 'outside_dhaka')", name="key_valid"),
        CheckConstraint("fee_poisha >= 0", name="fee_not_negative"),
    )

    key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    fee_poisha: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
