import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.mixins import IdMixin, TenantMixin


class SourceListing(IdMixin, Base):
    """A listing discovered on an external source. Global (not tenant-owned):
    the same public ad is the same row for every agency. Never holds anything
    beyond what the source's own ad page shows."""

    __tablename__ = "source_listings"
    __table_args__ = (
        Index(
            "ix_source_listings_source_external",
            "source",
            "external_id",
            unique=True,
        ),
        CheckConstraint(
            "price_status IS NULL OR "
            "price_status IN ('numeric', 'negotiable', 'undisclosed', 'unknown')",
            name="price_status_valid",
        ),
        CheckConstraint(
            "seller_type IS NULL OR seller_type IN ('private_person', 'agency', 'unknown')",
            name="seller_type_valid",
        ),
    )

    source: Mapped[str] = mapped_column(String(30), nullable=False)
    external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)

    # Public identity and contact data.
    title: Mapped[str | None] = mapped_column(String(255))
    owner_name: Mapped[str | None] = mapped_column(String(120))
    owner_phone: Mapped[str | None] = mapped_column(String(32))
    seller_type: Mapped[str | None] = mapped_column(String(20))

    # Raw and normalized geography. Raw names are retained without guessing city_id.
    province_name: Mapped[str | None] = mapped_column(String(100))
    city_name: Mapped[str | None] = mapped_column(String(100))
    location_raw: Mapped[str | None] = mapped_column(String(500))
    address: Mapped[str | None] = mapped_column(String(255))
    location_url: Mapped[str | None] = mapped_column(String(500))
    city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"))
    district: Mapped[str | None] = mapped_column(String(80))

    # Classification and physical attributes, aligned with Property.
    deal_type: Mapped[str | None] = mapped_column(String(20))
    property_types: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")
    land_area_m2: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    built_area_m2: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    rooms: Mapped[int | None] = mapped_column(Integer)
    floor: Mapped[int | None] = mapped_column(Integer)
    total_floors: Mapped[int | None] = mapped_column(Integer)
    total_units: Mapped[int | None] = mapped_column(Integer)
    build_year: Mapped[int | None] = mapped_column(Integer)
    direction: Mapped[str | None] = mapped_column(String(10))
    is_corner: Mapped[bool | None] = mapped_column(Boolean)
    amenities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")
    custom_amenities: Mapped[list[str]] = mapped_column(JSONB, nullable=False, server_default="[]")

    # Legal and occupancy attributes. NULL means not stated/unknown.
    document_type: Mapped[str | None] = mapped_column(String(20))
    document_note: Mapped[str | None] = mapped_column(String(200))
    ownership_dang: Mapped[int | None] = mapped_column(Integer)
    is_divided: Mapped[bool | None] = mapped_column(Boolean)
    deed_scope: Mapped[str | None] = mapped_column(String(20))
    ownership_kind: Mapped[str | None] = mapped_column(String(10))
    occupancy: Mapped[str | None] = mapped_column(String(20))
    vacate_date: Mapped[date | None]

    # Whole-Toman prices and deal terms.
    price_total: Mapped[int | None] = mapped_column(BigInteger)
    price_per_m2: Mapped[int | None] = mapped_column(BigInteger)
    deposit: Mapped[int | None] = mapped_column(BigInteger)
    monthly_rent: Mapped[int | None] = mapped_column(BigInteger)
    convertible_options: Mapped[list[dict[str, int]]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    price_status: Mapped[str | None] = mapped_column(String(20))
    price_note: Mapped[str | None] = mapped_column(String(500))
    contract_end_date: Mapped[date | None]
    delivery_date: Mapped[date | None]
    payment_terms: Mapped[str | None] = mapped_column(String(1000))
    posted_at: Mapped[date | None]
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    is_gone: Mapped[bool] = mapped_column(nullable=False, server_default="false")

    gone_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class SourceListingFieldEvidence(IdMixin, Base):
    """Append-only, compact evidence for extracted field values; no page snapshots."""

    __tablename__ = "source_listing_field_evidence"
    __table_args__ = (
        Index("ix_source_listing_evidence_listing_field", "source_listing_id", "field_name"),
        CheckConstraint(
            "confidence IS NULL OR confidence BETWEEN 0 AND 1", name="confidence_range"
        ),
    )

    source_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_listings.id", ondelete="CASCADE"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(60), nullable=False)
    observed_value: Mapped[object | None] = mapped_column(JSONB, nullable=True)
    source_section: Mapped[str] = mapped_column(String(80), nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(40), nullable=False)
    confidence: Mapped[object | None] = mapped_column(Numeric(4, 3))
    conflict_detected: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ListingInbox(IdMixin, TenantMixin, Base):
    """Per-agency state on a SourceListing, assigned to one agency user."""

    __tablename__ = "listing_inbox"
    __table_args__ = (
        Index("ix_listing_inbox_agency_source", "agency_id", "source_listing_id", unique=True),
        Index("ix_listing_inbox_agency_assigned_status", "agency_id", "assigned_user_id", "status"),
        UniqueConstraint("agency_id", "id", name="uq_listing_inbox_agency_id_id"),
        ForeignKeyConstraint(
            ["agency_id", "assigned_user_id"],
            ["users.agency_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_listing_inbox_agency_assigned_user",
        ),
    )

    source_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_listings.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="new")
    converted_property_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("properties.id", ondelete="SET NULL")
    )
    assigned_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ListingInboxEvent(IdMixin, TenantMixin, Base):
    """Append-only assignment and rejection audit trail for one agency inbox row."""

    __tablename__ = "listing_inbox_events"
    __table_args__ = (
        Index("ix_listing_inbox_events_inbox_created", "listing_inbox_id", "created_at"),
        CheckConstraint(
            "event_type IN ('rejected', 'assigned')",
            name="event_type_valid",
        ),
        CheckConstraint(
            "(event_type = 'rejected' AND reason IS NOT NULL AND length(trim(reason)) > 0 "
            "AND previous_assigned_user_id IS NULL AND assigned_user_id IS NOT NULL) "
            "OR (event_type = 'assigned' AND reason IS NULL "
            "AND previous_assigned_user_id IS NOT NULL AND assigned_user_id IS NOT NULL)",
            name="event_payload_valid",
        ),
        ForeignKeyConstraint(
            ["agency_id", "listing_inbox_id"],
            ["listing_inbox.agency_id", "listing_inbox.id"],
            ondelete="CASCADE",
            name="fk_listing_inbox_events_agency_inbox",
        ),
        ForeignKeyConstraint(
            ["agency_id", "actor_user_id"],
            ["users.agency_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_listing_inbox_events_agency_actor",
        ),
        ForeignKeyConstraint(
            ["agency_id", "previous_assigned_user_id"],
            ["users.agency_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_listing_inbox_events_agency_previous_assignee",
        ),
        ForeignKeyConstraint(
            ["agency_id", "assigned_user_id"],
            ["users.agency_id", "users.id"],
            ondelete="RESTRICT",
            name="fk_listing_inbox_events_agency_assignee",
        ),
    )

    listing_inbox_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    previous_assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SourceIngestionRun(IdMixin, Base):
    """Global execution record for one source ingestion run."""

    __tablename__ = "source_ingestion_runs"
    __table_args__ = (
        Index(
            "ix_source_ingestion_runs_source_started",
            "source",
            "started_at",
        ),
        CheckConstraint(
            "source ~ '^[a-z0-9_]{2,30}$'",
            name="source_shape",
        ),
        CheckConstraint(
            "status IN ('running', 'succeeded', 'failed')",
            name="status_valid",
        ),
        CheckConstraint(
            "records_seen >= 0 AND listings_created >= 0 "
            "AND listings_updated >= 0 AND listings_marked_gone >= 0",
            name="counts_nonnegative",
        ),
    )

    source: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default="running",
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    records_seen: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
    )
    listings_created: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
    )
    listings_updated: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
    )
    listings_marked_gone: Mapped[int] = mapped_column(
        nullable=False,
        server_default="0",
    )

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class ListingInboxPin(IdMixin, TenantMixin, Base):
    """A personal pin belonging to one advisor and one agency inbox item."""

    __tablename__ = "listing_inbox_pins"
    __table_args__ = (
        UniqueConstraint(
            "agency_id", "listing_inbox_id", "user_id", name="uq_listing_inbox_pins_user_listing"
        ),
        ForeignKeyConstraint(
            ["agency_id", "listing_inbox_id"],
            ["listing_inbox.agency_id", "listing_inbox.id"],
            ondelete="CASCADE",
            name="fk_listing_inbox_pins_agency_inbox",
        ),
        ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_listing_inbox_pins_agency_user",
        ),
        Index("ix_listing_inbox_pins_user_created", "agency_id", "user_id", "created_at"),
    )

    listing_inbox_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


# File: apps/api/app/db/models/listing.py
# اضافه کن به انتهای فایل، بعد از کلاس ListingInboxPin:

class SourceListingHide(IdMixin, TenantMixin, Base):
    """A personal, permanent 'remove from my view' marker on a not-yet-adopted
    SourceListing. Scoped to one user; other users (even in the same agency)
    still see the listing."""

    __tablename__ = "source_listing_hides"
    __table_args__ = (
        UniqueConstraint(
            "source_listing_id", "user_id", name="uq_source_listing_hides_user_listing"
        ),
        ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_source_listing_hides_agency_user",
        ),
        Index("ix_source_listing_hides_user_created", "agency_id", "user_id", "created_at"),
    )

    source_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_listings.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SourceListingPin(IdMixin, TenantMixin, Base):
    """A personal pin on a collected SourceListing, belonging to one user.

    Deliberately separate from ListingInboxPin (which pins an agency inbox row):
    a collected-catalogue pin is per user and never touches the inbox workflow.
    """

    __tablename__ = "source_listing_pins"
    __table_args__ = (
        UniqueConstraint(
            "source_listing_id", "user_id", name="uq_source_listing_pins_user_listing"
        ),
        ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_source_listing_pins_agency_user",
        ),
        Index("ix_source_listing_pins_user_created", "agency_id", "user_id", "created_at"),
    )

    source_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_listings.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

class SourceListingNote(IdMixin, TenantMixin, Base):
    """A personal, private note one user keeps on a collected SourceListing.
    Independent of the agency inbox workflow; visible only to its author."""

    __tablename__ = "source_listing_notes"
    __table_args__ = (
        UniqueConstraint(
            "source_listing_id", "user_id", name="uq_source_listing_notes_user_listing"
        ),
        ForeignKeyConstraint(
            ["agency_id", "user_id"],
            ["users.agency_id", "users.id"],
            ondelete="CASCADE",
            name="fk_source_listing_notes_agency_user",
        ),
        CheckConstraint(
            "length(trim(text)) > 0",
            name="ck_source_listing_notes_text_nonempty",
        ),
    )

    source_listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("source_listings.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    text: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
