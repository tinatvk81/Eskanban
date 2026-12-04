from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import IdMixin, TenantMixin, TimestampMixin


class AgencyNeighborhoodExclusion(IdMixin, TenantMixin, TimestampMixin, Base):
    """Agency-wide neighborhood ban set by a Manager.

    Independent of any user's own NeighborhoodPreference, and never touches
    SourceListing.is_gone/gone_at. An agency-level ban always wins over a
    user's own include rule for the same (city, district).
    """

    __tablename__ = "agency_neighborhood_exclusions"
    __table_args__ = (
        UniqueConstraint(
            "agency_id",
            "city_id",
            "district",
            name="uq_agency_neighborhood_exclusions_city_district",
        ),
        CheckConstraint(
            "length(trim(district)) > 0",
            name="ck_agency_neighborhood_exclusions_district_nonempty",
        ),
        Index(
            "ix_agency_neighborhood_exclusions_agency_city",
            "agency_id",
            "city_id",
        ),
    )

    city_id: Mapped[int] = mapped_column(
        ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
    )
    district: Mapped[str] = mapped_column(String(80), nullable=False)
