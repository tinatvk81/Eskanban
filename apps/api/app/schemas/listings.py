import uuid
from datetime import date

from pydantic import BaseModel, Field


class ListingOut(BaseModel):
    id: uuid.UUID
    source: str
    external_id: str
    url: str
    title: str | None
    owner_name: str | None
    owner_phone: str | None
    seller_type: str | None
    province_name: str | None
    city_name: str | None
    location_raw: str | None
    address: str | None
    location_url: str | None
    city_id: int | None
    district: str | None
    deal_type: str | None
    property_types: list[str]
    land_area_m2: float | None
    built_area_m2: float | None
    rooms: int | None
    floor: int | None
    total_floors: int | None
    total_units: int | None
    build_year: int | None
    direction: str | None
    is_corner: bool | None
    amenities: list[str]
    custom_amenities: list[str]
    document_type: str | None
    document_note: str | None
    ownership_dang: int | None
    is_divided: bool | None
    deed_scope: str | None
    ownership_kind: str | None
    occupancy: str | None
    vacate_date: date | None
    price_total: int | None
    price_per_m2: int | None
    deposit: int | None
    monthly_rent: int | None
    convertible_options: list[dict]
    price_status: str | None
    price_note: str | None
    contract_end_date: date | None
    delivery_date: date | None
    payment_terms: str | None
    posted_at: date | None
    is_gone: bool
    status: str  # from listing_inbox: new / dismissed / converted
    converted_property_id: uuid.UUID | None

    model_config = {"from_attributes": True}


class ListingPage(BaseModel):
    items: list[ListingOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AddFromLinkIn(BaseModel):
    """Manual add in S1 (no connector yet). Only `url` is required; everything
    else is whatever the advisor can see on the source page right now."""

    url: str = Field(max_length=500)
    title: str | None = Field(default=None, max_length=255)
    owner_name: str | None = Field(default=None, max_length=120)
    owner_phone: str | None = Field(default=None, max_length=32)
    address: str | None = Field(default=None, max_length=255)
    city_id: int | None = None
    district: str | None = Field(default=None, max_length=80)
    deal_type: str | None = None
    property_types: list[str] = Field(default_factory=list)
    price_total: int | None = None
    deposit: int | None = None
    monthly_rent: int | None = None

class CollectedListingOut(ListingOut):
    """A global source listing, optionally adopted into the current agency inbox."""

    status: str | None = None
    converted_property_id: uuid.UUID | None = None


class CollectedListingPage(BaseModel):
    items: list[CollectedListingOut]
    total: int
    page: int
    page_size: int
    total_pages: int

