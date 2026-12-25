"""ListingConnector implementation for the "nabsh2" source (2nabsh.com, contracts F7).

Implements app.ingest.contracts.ListingConnector exactly:

    source_key -> "nabsh2"
    fetch_listings() -> Iterable[RawListing | OutOfScopeListing]
    fetch_by_url(url) -> RawListing | OutOfScopeListing

Integration points (apps/api) -- NOT yet applied to the real files, since
this sandbox does not have them (see the chat reply for what's needed to
turn this into a real patch):

1. app/domain/sources.py -- append one SourceInfo row (status PLANNED):
       SourceInfo("nabsh2", "۲نبش", "2nabsh", SourceStatus.PLANNED,
                  ("2nabsh.com", "www.2nabsh.com"))
2. app/ingest/registry.py -- CONNECTORS["nabsh2"] = Nabsh2Connector
3. docs/listing-sources.md -- mirror the same row.

Access gate evidence (2026-12-25): NOT checked -- robots.txt for
2nabsh.com has not been read from this environment. Confirm it allows the
search/detail paths used here before enabling this source for real.

Field mapping assumptions (see app.ingest.nabsh2 module docstring for the
parsing-level assumptions; this list is mapping-level only):
- deal_type: 2nabsh has 6 raw deal types (sale/rent/mortgage/pre_sale/
  exchange/participation); this project's NormalizedListing only has
  sale/rent. Mapping used: sale, pre_sale -> "sale"; rent, mortgage ->
  "rent"; exchange, participation -> "sale" (closest bucket, LOW
  confidence ~40% -- these two don't really fit either bucket). The raw
  value is preserved under "nabsh2_deal_type_raw" either way.
- property_types: only "apartment" was ever observed as a real per-item
  value; the rest of the mapping (house/villa/land/etc.) is a best guess
  from the UI filter labels (see nabsh2.py). Unrecognized values fall back
  to ("other",) and are preserved under "nabsh2_type_raw".
- amenities/custom_amenities: only "elevator"/"parking"/"warehouse"
  (->"storage") are mapped to this project's vocabulary; every other
  2nabsh facility token (closet, painted, cctv, heating, ...) is passed
  through verbatim under custom_amenities rather than dropped.
- owner_phone: 2nabsh masks phone numbers on every page this connector can
  see (e.g. "0915xxx6957"). owner_phone is therefore left None; the masked
  value is preserved under "nabsh2_phone_masked" so it's visible for
  manual follow-up, but it CANNOT auto-fill a usable phone number the way
  sesooot's can. Flagged for the user to decide if this is acceptable.
- document_type / deed_scope / occupancy: 2nabsh's features.deed
  ("owner", possibly other values) and features.in_use are NOT mapped to
  this project's document_type/occupancy vocab (unknown enum values on
  our side) -- preserved under "nabsh2_deed_raw" / "nabsh2_in_use_raw"
  only. Needs the real vocab list to map properly.
- url field on listings discovered via fetch_listings(): uses the CONFIRMED
  (2026-12-25) /s/<short_link> redirect (see nabsh2.build_detail_url_guess).
  It is a redirect link, not the final canonical URL, but real curl testing
  confirmed it 301s to the correct ad page.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.domain.districts import extract_district
from app.ingest.contracts import OutOfScopeListing, RawListing
from app.ingest.nabsh2 import (
    CITY_ID_MASHHAD,
    CITY_NAME_MASHHAD,
    DEAL_TYPES,
    PROPERTY_TYPE_FILTER_VALUES,
    AdDetail,
    amenity_tokens,
    build_detail_url_guess,
    fetch_ad_detail_by_url,
    iter_city_items,
)

_SALE_DEAL_TYPES = {"sale", "pre_sale"}
_RENT_DEAL_TYPES = {"rent", "mortgage"}
# Neither bucket really fits; mapped to "sale" as a low-confidence default.
_AMBIGUOUS_DEAL_TYPES = {"exchange", "participation"}

_PROPERTY_TYPE_MAP: dict[str, str] = {
    "apartment": "apartment",
    "house": "villa",
    "villa": "villa",
    "land": "land",
    "old_house": "demolishable",
    "garden": "garden",
    "office": "office",
    "commercial": "commercial_office",
    "residential_complex": "apartment",
    "apartment_hotel": "apartment",
    "hotel": "other",
    "factory": "other",
    "realestate": "other",
}


class Nabsh2Connector:
    """2nabsh.com real-estate connector, city-scoped (default: Mashhad)."""

    def __init__(
        self,
        city_id: int = CITY_ID_MASHHAD,
        city_name: str = CITY_NAME_MASHHAD,
        deal_types: tuple[str, ...] = DEAL_TYPES,
        property_types: tuple[str, ...] = PROPERTY_TYPE_FILTER_VALUES,
        request_delay: float = 0.8,
        timeout: float = 20.0,
    ) -> None:
        self.city_id = city_id
        self.city_name = city_name
        self.deal_types = deal_types
        self.property_types = property_types
        self.request_delay = request_delay
        self.timeout = timeout

    # ------------------------------------------------------------------
    # ListingConnector protocol
    # ------------------------------------------------------------------

    @property
    def source_key(self) -> str:
        return "nabsh2"

    def fetch_listings(self) -> Iterable[RawListing | OutOfScopeListing]:
        """In-scope listings for the configured city (default Mashhad).

        Every item already carries full detail-level data from the search
        API itself (confirmed in the fixtures: list-card items and the
        single-ad ssrProperty are the same JSON shape), so -- unlike
        sesooot -- no per-card detail-page fetch is needed here.
        """
        seen: set[int] = set()
        for detail in iter_city_items(
            city_id=self.city_id,
            deal_types=self.deal_types,
            property_types=self.property_types,
            request_delay=self.request_delay,
            timeout=self.timeout,
        ):
            if detail.id in seen:
                continue
            seen.add(detail.id)
            yield self._to_raw_listing(detail)

    def fetch_by_url(self, url: str) -> RawListing | OutOfScopeListing:
        """One ad identified from a pasted 2nabsh URL.

        2nabsh pages are self-describing JSON, so the URL is fetched
        exactly as given -- no code/slug extraction needed (unlike
        sesooot.fetch_by_url).
        """
        try:
            detail = fetch_ad_detail_by_url(url, timeout=self.timeout)
        except ValueError as exc:
            return OutOfScopeListing(
                source=self.source_key, external_id=url, url=url,
                reason=f"unresolvable_url: {exc}",
            )
        if detail.city_id != self.city_id:
            return OutOfScopeListing(
                source=self.source_key,
                external_id=str(detail.id),
                url=url,
                reason=f"outside_scope_city: city_id={detail.city_id} ({detail.city_name})",
            )
        return self._to_raw_listing(detail, resolved_url=url)

    # ------------------------------------------------------------------
    # RawListing construction
    # ------------------------------------------------------------------

    def _to_raw_listing(
        self, detail: AdDetail, resolved_url: str | None = None
    ) -> dict[str, object]:
        evidence: list[dict[str, object]] = []

        def ev(field_name: str, value: object, section: str, method: str = "json_field") -> None:
            evidence.append(
                {
                    "field_name": field_name,
                    "value": value,
                    "source_section": section,
                    "extraction_method": method,
                }
            )

        deal_type = self._deal_type(detail.deal_type_raw)
        ev("deal_type", detail.deal_type_raw, "deal_type", "json_field")

        property_types = self._property_types(detail.type_raw)
        if detail.type_raw:
            ev("property_types", detail.type_raw, "type", "json_field")

        amenities, custom_amenities = amenity_tokens(detail.facilities_raw)
        if detail.facilities_raw:
            ev("amenities", detail.facilities_raw, "facilities", "json_field")

        seller_type = self._seller_type(detail.registered_by_raw)
        if detail.registered_by_raw:
            ev("seller_type", detail.registered_by_raw, "registered_by", "json_field")

        for field_name, value, section in (
            ("title", detail.title or None, "title"),
            ("price_total", detail.price, "price"),
            ("price_per_m2", detail.price_per_meter, "price_per_meter"),
            ("deposit", detail.guarantee, "guarantee"),
            ("monthly_rent", detail.rent, "rent"),
            ("built_area_m2", detail.built_area_m2, "features.infrastructure_area"),
            ("land_area_m2", detail.land_area_m2, "features.land_area"),
            ("rooms", detail.rooms, "features.bedroom_count"),
            ("floor", detail.floor, "features.floor"),
            ("total_floors", detail.total_floors, "features.floor_count"),
            ("build_year", detail.build_year, "derived: created_at_jalali - features.age"),
            ("direction", detail.direction_raw, "features.position"),
            ("ownership_dang", detail.ownership_dang, "features.dengue"),
        ):
            if value is not None:
                ev(field_name, value, section)

        location_raw = " - ".join(
            part for part in (detail.city_name, detail.district_name_raw, detail.street) if part
        ) or None
        if location_raw:
            ev("location_raw", location_raw, "city_name/district_name/street")

        district = extract_district(
            self.city_name, detail.district_name_raw, detail.street, detail.title
        )
        if district:
            ev("district", district, "district_name/street/title", "lexicon")

        posted_at = None
        if detail.created_at_jalali:
            posted_at = detail.created_at_jalali  # kept as Jalali string; convert at the mapper if a date object is required
            ev("posted_at", detail.created_at_jalali, "created_at_jalali")

        observed: set[str] = {e["field_name"] for e in evidence}
        if detail.title:
            observed.add("title")

        url = resolved_url or build_detail_url_guess(detail)

        return {
            # NormalizedListing-shaped keys
            "source": self.source_key,
            "external_id": str(detail.id),
            "url": url,
            "title": detail.title or None,
            "owner_name": detail.owner_name,
            "owner_phone": None,  # see module docstring: 2nabsh masks phones
            "seller_type": seller_type,
            "province_name": None,  # not provided by this source
            "city_name": detail.city_name,
            "location_raw": location_raw,
            "address": location_raw,  # 2nabsh has no free-text address, only city/district/street
            "location_url": (
                f"https://neshan.org/maps/@{detail.latitude},{detail.longitude}"
                if detail.latitude and detail.longitude else None
            ),
            "city_id": None,  # this project's own city_id, not 2nabsh's -- left to the mapper
            "district": district,
            "deal_type": deal_type,
            "property_types": property_types,
            "land_area_m2": detail.land_area_m2,
            "built_area_m2": detail.built_area_m2,
            "rooms": detail.rooms,
            "floor": detail.floor,
            "total_floors": detail.total_floors,
            "total_units": None,
            "build_year": detail.build_year,
            "direction": detail.direction_raw,
            "is_corner": None,  # not present in this source despite the site's own name :)
            "amenities": amenities,
            "custom_amenities": custom_amenities,
            "document_type": None,  # see module docstring: needs real vocab to map features.deed
            "document_note": detail.deed_raw,
            "ownership_dang": detail.ownership_dang,
            "is_divided": None,
            "deed_scope": None,
            "ownership_kind": None,
            "occupancy": None,
            "vacate_date": None,
            "price_total": detail.price,
            "price_per_m2": detail.price_per_meter,
            "deposit": detail.guarantee,
            "monthly_rent": detail.rent,
            "convertible_options": (),
            "price_status": None,
            "price_note": None,
            "contract_end_date": None,
            "delivery_date": None,
            "payment_terms": None,
            "posted_at": posted_at,
            "observed_fields": frozenset(observed),
            "field_evidence": tuple(evidence),
            # Source-specific extras (mapper.py may ignore or lift later)
            "nabsh2_type_raw": detail.type_raw,
            "nabsh2_deal_type_raw": detail.deal_type_raw,
            "nabsh2_district_name": detail.district_name_raw,
            "nabsh2_district_id": detail.district_id,
            "nabsh2_street": detail.street,
            "nabsh2_images": detail.images,
            "nabsh2_description": detail.description,
            "nabsh2_registered_by_raw": detail.registered_by_raw,
            "nabsh2_agency_name": detail.agency_name,
            "nabsh2_agency_phone_masked": detail.agency_phone_masked,
            "nabsh2_phone_masked": detail.owner_phone_masked,
            "nabsh2_deed_raw": detail.deed_raw,
            "nabsh2_short_link": detail.short_link,
            "nabsh2_slug": detail.slug,
        }

    # ------------------------------------------------------------------
    # Small mappers
    # ------------------------------------------------------------------

    def _deal_type(self, deal_type_raw: str | None) -> str | None:
        if deal_type_raw in _SALE_DEAL_TYPES:
            return "sale"
        if deal_type_raw in _RENT_DEAL_TYPES:
            return "rent"
        if deal_type_raw in _AMBIGUOUS_DEAL_TYPES:
            return "sale"  # LOW confidence, see module docstring
        return None

    def _property_types(self, type_raw: str | None) -> tuple[str, ...]:
        if type_raw and type_raw in _PROPERTY_TYPE_MAP:
            return (_PROPERTY_TYPE_MAP[type_raw],)
        return ("other",)

    def _seller_type(self, registered_by_raw: str | None) -> str | None:
        if registered_by_raw == "owner":
            return "private_person"
        if registered_by_raw in ("realtor", "agency"):
            return "agency"
        return "unknown" if registered_by_raw else None
