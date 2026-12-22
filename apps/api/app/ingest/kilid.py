"""Offline parser for Kilid's public, server-rendered listing pages.

Only structured listing fields are retained; descriptions, images, contact details,
and unmasked phone numbers are deliberately not persisted.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any
from urllib.parse import urlparse

from app.ingest.contracts import OutOfScopeListing

BASE_URL = "https://kilid.com"
_CATEGORY_PATHS = ("/buy/mashhad", "/rent/mashhad")
_DETAIL_RE = re.compile(r"^/detail/([0-9]+)/?$")
_PROPERTY_TYPES = {
    "APARTMENT": "apartment",
    "APARTMENT_TOWER": "apartment",
    "VILLA": "villa",
    "VILLA_GARDEN": "villa",
    "LAND": "land",
    "OLD_HOUSE": "old_house",
    "SHOP": "shop",
    "OFFICE": "office",
    "COMMERCIAL": "commercial_office",
    "WORKSHOP": "workshop",
    "INDUSTRIAL": "industrial",
    "GARDEN": "garden",
    "EDUCATIONAL": "educational",
}
_SHORT_TERM_TERMS = (
    "روزانه",
    "ساعتی",
    "کوتاه مدت",
    "کوتاه‌مدت",
    "شبانه",
    "سوئیت",
    "سوییت",
    "اقامتگاه",
)
_FEATURES = {
    "JACUZZI": "jacuzzi",
    "POOL": "pool",
    "SAUNA": "sauna",
    "GYM": "gym",
    "BALCONY": "balcony",
    "CAMERA": "security",
    "OPEN_KITCHEN": "open_kitchen",
    "ROOF_GARDEN": "roof_garden",
    "ELEVATOR": "elevator",
    "STORAGE": "storage",
    "PARKING": "parking",
}


def _rsc_chunks(html: str) -> list[str]:
    chunks: list[str] = []
    for match in re.finditer(r"self\.__next_f\.push\((\[.*?\])\)", html, re.S):
        try:
            payload = json.loads(match.group(1))
        except (TypeError, json.JSONDecodeError):
            continue
        if len(payload) > 1 and isinstance(payload[1], str):
            chunks.append(payload[1])
    return chunks


def _decode_after(text: str, marker: str, expected: type) -> Any | None:
    start = text.find(marker)
    if start < 0:
        return None
    start += len(marker)
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, expected) else None


def _decode_listing_for_id(text: str, external_id: str) -> dict[str, Any] | None:
    """Find the listing object matching the detail URL among RSC references."""
    decoder = json.JSONDecoder()
    marker = '"listing":'
    search_from = 0

    while True:
        position = text.find(marker, search_from)
        if position < 0:
            return None

        start = position + len(marker)
        fragment = text[start:].lstrip()

        try:
            value, _ = decoder.raw_decode(fragment)
        except json.JSONDecodeError:
            search_from = start
            continue

        if isinstance(value, dict) and str(value.get("id")) == external_id:
            return value

        search_from = start


def parse_category_html(html: str, category_url: str) -> tuple[list[str], int]:
    """Return detail URLs and the rendered page count, without guessing pagination."""
    parsed = urlparse(category_url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "kilid.com"
        or parsed.path not in _CATEGORY_PATHS
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("unsupported Kilid category URL")
    chunks = _rsc_chunks(html)
    joined = "\n".join(chunks)
    # The listing array is embedded in a React Server Components payload.
    match = re.search(r'"initial":(\[)', joined)
    listings: list[dict[str, Any]] = []
    if match:
        value = _decode_after(joined[match.start() :], '"initial":', list)
        if isinstance(value, list):
            listings = [item for item in value if isinstance(item, dict)]
    urls = []
    for item in listings:
        external_id = item.get("id")
        if isinstance(external_id, (str, int)) and str(external_id).isdigit():
            urls.append(f"{BASE_URL}/detail/{external_id}")
    pages_match = re.search(r'"totalPages":([0-9]+)', joined)
    total_pages = min(max(int(pages_match.group(1)), 1), 10) if pages_match else 1
    return list(dict.fromkeys(urls)), total_pages


def parse_detail_html(html: str, url: str) -> dict[str, object] | OutOfScopeListing | None:
    """Parse a Kilid detail page; only explicit OWNER listings enter the feed."""
    parsed_url = urlparse(url)
    match = _DETAIL_RE.fullmatch(parsed_url.path)
    if (
        parsed_url.scheme != "https"
        or parsed_url.netloc != "kilid.com"
        or not match
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise ValueError("unsupported Kilid detail URL")
    external_id = match.group(1)
    joined = "\n".join(_rsc_chunks(html))
    listing = _decode_listing_for_id(joined, external_id)
    if listing is None:
        return None
    publisher = listing.get("publisherKind")
    if publisher != "OWNER":
        # Agency and unknown publisher types are not imported as owner listings.
        return None

    location = listing.get("location")
    location_label = location.get("label") if isinstance(location, dict) else None
    if not isinstance(location_label, str):
        location_label = ""
    parts = [part.strip() for part in location_label.split("-", 1)]
    city = parts[0] if parts else None
    district = parts[1] if len(parts) > 1 else None
    if city != "مشهد":
        return OutOfScopeListing("kilid", external_id, url, "outside_mashhad_scope")

    title = listing.get("title") if isinstance(listing.get("title"), str) else ""
    description = listing.get("description") if isinstance(listing.get("description"), str) else ""
    if any(term in f"{title} {description}" for term in _SHORT_TERM_TERMS):
        return OutOfScopeListing("kilid", external_id, url, "short_term_rental")

    def clean(value: object) -> object:
        return None if value in (None, "", "$undefined") else value

    listing_type = listing.get("listingType")
    price_value = clean(listing.get("priceToman"))
    rent_value = clean(listing.get("rentToman"))
    if listing_type == "BUY":
        deal_type = "presale" if "پیش فروش" in title or "پیش‌فروش" in title else "sale"
    elif listing_type == "RENT":
        deal_type = "mortgage" if price_value is not None and rent_value in (None, 0) else "rent"
    else:
        return OutOfScopeListing("kilid", external_id, url, "unsupported_deal_type")

    specs = listing.get("specs") if isinstance(listing.get("specs"), dict) else {}
    features = listing.get("features") if isinstance(listing.get("features"), list) else []
    property_type = _PROPERTY_TYPES.get(str(listing.get("propertyType", "")))
    published = listing.get("publishedAt")
    posted_at = None
    if isinstance(published, str):
        try:
            posted_at = date.fromisoformat(published[:10]).isoformat()
        except ValueError:
            pass

    result: dict[str, object] = {
        "external_id": external_id,
        "url": url,
        "title": title,
        "seller_type": "private_person",
        "province_name": "خراسان رضوی",
        "city_name": city,
        "location_raw": location_label or None,
        "district": district,
        "deal_type": deal_type,
        "property_types": [property_type] if property_type else [],
        "built_area_m2": clean(listing.get("areaM2")),
        "rooms": clean(listing.get("rooms")),
        "build_year": clean(specs.get("yearBuilt")),
        "floor": clean(specs.get("floor")),
        "total_floors": clean(specs.get("totalFloors")),
        "price_total": price_value if deal_type in {"sale", "presale"} else None,
        "deposit": price_value if deal_type in {"rent", "mortgage"} else None,
        "monthly_rent": rent_value if deal_type == "rent" else None,
        "price_status": (
            "negotiable" if listing.get("agreedPrice") and price_value is None else None
        ),
        "posted_at": posted_at,
        "amenities": sorted(
            {
                *[value for source_key, value in _FEATURES.items() if source_key in features],
                *(["elevator"] if specs.get("elevator") is True else []),
                *(["storage"] if specs.get("storage") is True else []),
                *(
                    ["parking"]
                    if isinstance(specs.get("parkingCount"), int) and specs["parkingCount"] > 0
                    else []
                ),
            }
        ),
        "observed_fields": [
            "title",
            "seller_type",
            "province_name",
            "city_name",
            "location_raw",
            "district",
            "deal_type",
            "property_types",
            "built_area_m2",
            "rooms",
            "build_year",
            "floor",
            "total_floors",
            "price_total",
            "deposit",
            "monthly_rent",
            "posted_at",
            "amenities",
        ],
    }
    if listing.get("agreedPrice") and price_value is None:
        result["price_note"] = "قیمت توافقی"
        result["observed_fields"].append("price_note")
    return result
