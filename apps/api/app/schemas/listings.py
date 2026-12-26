import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class PersonRef(BaseModel):
    id: uuid.UUID
    full_name: str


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
    status: str
    converted_property_id: uuid.UUID | None
    assigned_user_id: uuid.UUID
    assigned_user_name: str
    is_pinned: bool = False

    model_config = {"from_attributes": True}


class ListingPage(BaseModel):
    items: list[ListingOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AddFromLinkIn(BaseModel):
    """Manual add; a new agency inbox row is assigned to the authenticated user."""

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


class ListingDismissIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class ListingAssignmentIn(BaseModel):
    assigned_user_id: uuid.UUID


class ListingEventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    reason: str | None
    actor: PersonRef
    previous_assignee: PersonRef | None
    assignee: PersonRef | None
    created_at: datetime


class CollectedListingOut(BaseModel):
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
    status: str | None = None
    converted_property_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    assigned_user_name: str | None = None
    # Personal state of the current actor only (never another user's):
    is_pinned: bool = False
    already_added: bool = False
    property_id: uuid.UUID | None = None
    note: str | None = None

    model_config = {"from_attributes": True}


class CollectedListingPage(BaseModel):
    items: list[CollectedListingOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AddToPropertyIn(BaseModel):
    """Only the required property values a collected listing may be missing.

    Everything else is copied from the source listing; no fabricated data.
    """

    city_id: int | None = Field(default=None, ge=1)
    deal_type: str | None = Field(default=None, pattern="^(sale|presale|rent|mortgage)$")


class AddToPropertyOut(BaseModel):
    property_id: uuid.UUID
    deal_type: str
    city_id: int
    district: str | None = None
    source: str | None = None
    source_url: str | None = None


class NeighborhoodPreferenceIn(BaseModel):
    city_id: int = Field(ge=1)
    district: str = Field(min_length=1, max_length=80)
    mode: Literal["include", "exclude"]


class NeighborhoodPreferenceReplaceIn(BaseModel):
    items: list[NeighborhoodPreferenceIn] = Field(default_factory=list, max_length=500)


class NeighborhoodPreferenceOut(BaseModel):
    city_id: int
    city_name: str
    district: str
    mode: Literal["include", "exclude"]


class NeighborhoodPreferencePage(BaseModel):
    items: list[NeighborhoodPreferenceOut]


class AgencyNeighborhoodExclusionIn(BaseModel):
    city_id: int = Field(ge=1)
    district: str = Field(min_length=1, max_length=80)


class AgencyNeighborhoodExclusionReplaceIn(BaseModel):
    items: list[AgencyNeighborhoodExclusionIn] = Field(default_factory=list, max_length=500)


class AgencyNeighborhoodExclusionOut(BaseModel):
    city_id: int
    city_name: str
    district: str


class AgencyNeighborhoodExclusionPage(BaseModel):
    items: list[AgencyNeighborhoodExclusionOut]
