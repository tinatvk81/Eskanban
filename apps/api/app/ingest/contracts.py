from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Protocol, TypeAlias

RawListing: TypeAlias = Mapping[str, object]


@dataclass(frozen=True, slots=True)
class OutOfScopeListing:
    """A positively identified source listing that has moved outside ingestion scope."""

    source: str
    external_id: str
    url: str
    reason: str


@dataclass(frozen=True, slots=True)
class FetchDegraded:
    """A detail page that Divar served as an empty/anti-bot shell instead of
    real post data (token=='' and all sections empty). This is NOT a
    confirmed out-of-scope listing: it should be retried on a later
    ingestion cycle, not recorded as gone/removed."""

    source: str
    external_id: str
    url: str


@dataclass(frozen=True, slots=True)
class FieldEvidence:
    """A compact observation supporting one extracted field; never stores page text/HTML."""

    field_name: str
    value: object
    source_section: str
    extraction_method: str
    confidence: Decimal | None = None


@dataclass(frozen=True, slots=True)
class NormalizedListing:
    """Source-independent property data ready for persistence.

    ``observed_fields`` distinguishes an absent field (keep prior value on refresh)
    from an explicitly observed empty/unknown value (clear prior value).
    ``None`` preserves the legacy constructor behavior: all persisted fields observed.
    """

    source: str
    external_id: str
    url: str
    title: str | None = None
    owner_name: str | None = None
    owner_phone: str | None = None
    seller_type: str | None = None  # private_person / agency / unknown
    province_name: str | None = None
    city_name: str | None = None
    location_raw: str | None = None
    address: str | None = None
    location_url: str | None = None
    city_id: int | None = None
    district: str | None = None
    deal_type: str | None = None
    property_types: tuple[str, ...] = ()
    land_area_m2: Decimal | None = None
    built_area_m2: Decimal | None = None
    rooms: int | None = None
    floor: int | None = None
    total_floors: int | None = None
    total_units: int | None = None
    build_year: int | None = None
    direction: str | None = None
    is_corner: bool | None = None
    amenities: tuple[str, ...] = ()
    custom_amenities: tuple[str, ...] = ()
    document_type: str | None = None
    document_note: str | None = None
    ownership_dang: int | None = None
    is_divided: bool | None = None
    deed_scope: str | None = None
    ownership_kind: str | None = None
    occupancy: str | None = None
    vacate_date: date | None = None
    price_total: int | None = None
    price_per_m2: int | None = None
    deposit: int | None = None
    monthly_rent: int | None = None
    convertible_options: tuple[Mapping[str, int], ...] = ()
    price_status: str | None = None
    price_note: str | None = None
    contract_end_date: date | None = None
    delivery_date: date | None = None
    payment_terms: str | None = None
    posted_at: date | None = None
    observed_fields: frozenset[str] | None = field(default=None, repr=False, compare=False)
    field_evidence: tuple[FieldEvidence, ...] = field(default=(), repr=False, compare=False)


class ListingConnector(Protocol):
    """Source-specific connector; yields public-page records and never writes to DB."""

    @property
    def source_key(self) -> str: ...

    def fetch_listings(self) -> Iterable[RawListing | OutOfScopeListing]: ...
