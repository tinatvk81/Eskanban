import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import IdMixin, TenantMixin, TimestampMixin


class NeighborhoodPreference(IdMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "neighborhood_preferences"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_neighborhood_preferences_agency_user",
        ),
        UniqueConstraint(
            "agency_id",
            "user_id",
            "city_id",
            "district",
            name="uq_neighborhood_preferences_user_city_district",
        ),
        CheckConstraint(
            "mode IN ('include', 'exclude')",
            name="ck_neighborhood_preferences_mode_valid",
        ),
        CheckConstraint(
            "length(trim(district)) > 0",
            name="ck_neighborhood_preferences_district_nonempty",
        ),
        Index(
            "ix_neighborhood_preferences_user_city",
            "agency_id",
            "user_id",
            "city_id",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="CASCADE"),
        nullable=False,
    )
    district: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(10), nullable=False)
