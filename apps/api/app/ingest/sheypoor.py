"""Offline parser for public Sheypoor HTML pages.

This module has no network or database dependency. It deliberately ignores image
URLs and never returns full ad descriptions or unmasked phone numbers.
"""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

from app.ingest.contracts import OutOfScopeListing

BASE_URL = "https://www.sheypoor.com"
_LISTING_ID_RE = re.compile(r"(?:-|/)(\d{6,})(?:\.html)?(?:[/?#]|$)")
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_SHORT_TERM_TERMS = (
    "اجاره کوتاه مدت",
    "اجاره روزانه",
    "سوئیت",
    "اقامتگاه",
    "real-estate-short-term-rental",
)
_BUSINESS_SIGNAL_RE = re.compile(
    r"(?:املاک|آژانس‌?املاک|مشاور‌?املاک|دفتر‌?املاک)[\s‌]+[آ-یA-Za-z0-9‌-]{2,}"
)
_PROPERTY_TYPES = {
    "آپارتمان": "apartment",
    "اپارتمان": "apartment",
    "Apartment": "apartment",
    "ویلا": "villa",
    "ویلایی": "villa",
    "House": "villa",
    "Villa": "villa",
    "باغ": "garden",
    "باغچه": "garden",
    "Garden": "garden",
    "زمین": "land",
    "Land": "land",
    "کلنگی": "demolishable",
    "مغازه": "shop",
    "تجاری": "commercial_office",
    "اداری": "office",
    "دفتر کار": "office",
    "کارگاه": "workshop",
    "سوله": "workshop",
}
_AMENITIES = {"Parking": "parking", "Storage": "storage", "Elevator": "elevator"}


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: list[str] = []
        self._script_type: str | None = None
        self._script_parts: list[str] = []
        self.text_parts: list[str] = []
        self.anchors: list[tuple[str, str]] = []
        self._anchor_href: str | None = None
        self._anchor_parts: list[str] = []
        self.meta: dict[str, str] = {}
        self._capture_title = False
        self.title_parts: list[str] = []
        self._capture_h1 = False
        self.h1_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if tag == "script":
            self._script_type = data.get("type")
            self._script_parts = []
        elif tag == "meta":
            key = data.get("property") or data.get("name")
            if key and data.get("content"):
                self.meta[key] = data["content"] or ""
        elif tag == "a":
            self._anchor_href = data.get("href")
            self._anchor_parts = []
        elif tag == "title":
            self._capture_title = True
        elif tag == "h1":
            self._capture_h1 = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._script_type == "application/ld+json":
            self.scripts.append("".join(self._script_parts))
            self._script_type = None
        elif tag == "a" and self._anchor_href is not None:
            self.anchors.append((self._anchor_href, " ".join(self._anchor_parts).strip()))
            self._anchor_href = None
            self._anchor_parts = []
        elif tag == "title":
            self._capture_title = False
        elif tag == "h1":
            self._capture_h1 = False

    def handle_data(self, data: str) -> None:
        if self._script_type == "application/ld+json":
            self._script_parts.append(data)
        cleaned = " ".join(data.split())
        if cleaned:
            self.text_parts.append(cleaned)
            if self._anchor_href is not None:
                self._anchor_parts.append(cleaned)
            if self._capture_title:
                self.title_parts.append(cleaned)
            if self._capture_h1:
                self.h1_parts.append(cleaned)


def _load_page(html: str) -> _PageParser:
    parser = _PageParser()
    parser.feed(html)
    return parser


def _jsonld_objects(parser: _PageParser) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for raw in parser.scripts:
        try:
            value = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            if isinstance(item, dict):
                result.append(item)
    return result


def _walk_breadcrumbs(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        if value.get("@type") == "BreadcrumbList":
            for entry in value.get("itemListElement", []):
                if not isinstance(entry, dict):
                    continue
                item = entry.get("item")
                name = entry.get("name") or (item.get("name") if isinstance(item, dict) else None)
                if isinstance(name, str):
                    found.append(name)
        for child in value.values():
            found.extend(_walk_breadcrumbs(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_walk_breadcrumbs(child))
    return list(dict.fromkeys(found))


def _first_offer(objects: list[dict[str, Any]]) -> dict[str, Any] | None:
    for obj in objects:
        if obj.get("@type") == "Offer":
            return obj
        main = obj.get("mainEntity")
        if isinstance(main, dict) and isinstance(main.get("offers"), dict):
            return main["offers"]
    return None


def _listing_entity(objects: list[dict[str, Any]]) -> dict[str, Any]:
    for obj in objects:
        if obj.get("@type") == "Offer":
            return obj
        main = obj.get("mainEntity")
        if isinstance(main, dict):
            return main
    return {}


def _number(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, dict):
        value = value.get("value")
    if not isinstance(value, (int, float, str)):
        return None
    raw = str(value).translate(_PERSIAN_DIGITS)
    digits = re.sub(r"[^0-9]", "", raw)
    return int(digits) if digits else None


def _value_from_property(properties: Any, *names: str) -> Any:
    if not isinstance(properties, list):
        return None
    wanted = {name.casefold() for name in names}
    for item in properties:
        if isinstance(item, dict) and str(item.get("name", "")).casefold() in wanted:
            return item.get("value")
    return None


def _deal_type(category: str, breadcrumbs: list[str], offer: dict[str, Any]) -> str | None:
    haystack = " ".join([category, *breadcrumbs, str(offer.get("category", ""))]).casefold()
    if any(term.casefold() in haystack for term in _SHORT_TERM_TERMS):
        return None
    if (
        "forSale" in str(offer.get("category", ""))
        or "خرید و فروش" in haystack
        or "فروش" in haystack
    ):
        return "sale"
    if "پیش خرید" in haystack or "پیش‌خرید" in haystack:
        return "presale"
    if "رهن" in haystack and "اجاره" not in haystack:
        return "mortgage"
    if "اجاره" in haystack:
        return "rent"
    return None


def _seller(parser: _PageParser, transient_text: str) -> tuple[str | None, str]:
    owner_name = None
    for href, label in parser.anchors:
        if "/users/" in href and label:
            owner_name = label[:120]
            break
    # Business identity must be explicit in the ad itself; generic account labels
    # and the page's recommended-agency carousel are not seller evidence.
    ad_text = transient_text.split("توضیحات:", 1)[-1]
    ad_text = ad_text.split("سلام، وقت بخیر.", 1)[0]
    ad_text = ad_text.split("آگهی های مشابه", 1)[0]
    if _BUSINESS_SIGNAL_RE.search(ad_text):
        return owner_name, "agency"
    return owner_name, "unknown"


def parse_category_html(html: str, base_url: str = BASE_URL) -> list[dict[str, str]]:
    """Return unique public listing URLs/IDs from a category page; no network calls."""
    parser = _load_page(html)
    found: dict[str, str] = {}
    for href, _label in parser.anchors:
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        if parsed.hostname not in {"sheypoor.com", "www.sheypoor.com"}:
            continue
        match = _LISTING_ID_RE.search(parsed.path)
        if not match or not parsed.path.startswith("/v/"):
            continue
        found[match.group(1)] = absolute
    return [{"external_id": key, "url": value} for key, value in found.items()]


def parse_detail_observation(html: str, url: str) -> dict[str, Any] | OutOfScopeListing | None:
    """Parse an in-scope ad or explicitly identify a known out-of-scope ad."""
    parser = _load_page(html)
    objects = _jsonld_objects(parser)
    offer = _first_offer(objects) or {}
    entity = _listing_entity(objects)
    breadcrumbs = _walk_breadcrumbs(objects)
    all_text = " ".join(parser.text_parts)
    category = " ".join(breadcrumbs)
    match = _LISTING_ID_RE.search(urlparse(url).path)
    external_id = match.group(1) if match else None
    if not external_id:
        return None

    category_haystack = " ".join(
        [category, *breadcrumbs, str(offer.get("category", ""))]
    ).casefold()
    if any(term.casefold() in category_haystack for term in _SHORT_TERM_TERMS):
        return OutOfScopeListing(
            source="sheypoor",
            external_id=external_id,
            url=url,
            reason="short_term_rental",
        )

    deal_type = _deal_type(category, breadcrumbs, offer)
    if deal_type is None:
        return None

    item = offer.get("itemOffered") if isinstance(offer.get("itemOffered"), dict) else entity
    address = item.get("address") if isinstance(item.get("address"), dict) else {}
    properties = item.get("additionalProperty", [])
    title = (
        offer.get("name") or entity.get("name") or (parser.h1_parts[0] if parser.h1_parts else None)
    )
    price = _number(
        offer.get("price") or (offer.get("offers") or {}).get("price")
        if isinstance(offer.get("offers"), dict)
        else offer.get("price")
    )
    area = _number(item.get("floorSize"))
    property_fa = _value_from_property(properties, "Property type (fa)")
    property_type = _PROPERTY_TYPES.get(str(property_fa))
    if property_type is None:
        # schema.org allows "@type" to be a single string or a list of types
        # (e.g. ["Product", "Apartment"]); a list is not a valid dict key.
        schema_type = item.get("@type")
        schema_type_map = {"Apartment": "apartment", "House": "villa", "Land": "land"}
        if isinstance(schema_type, list):
            property_type = next(
                (schema_type_map[t] for t in schema_type if t in schema_type_map), None
            )
        elif isinstance(schema_type, str):
            property_type = schema_type_map.get(schema_type)

    # Sheypoor's floorSize is the parcel/advertised area in these samples.
    # Do not infer built area from prose; only an explicit structured field can set it.
    built_area = _number(_value_from_property(properties, "Built area", "Building area", "زیربنا"))
    garden_context = bool(re.search(r"باغ|باغچه", str(title or "") + " " + all_text[:1200]))
    land_area = (
        area
        if property_type in {"garden", "land"} or (property_type == "villa" and garden_context)
        else None
    )
    if property_type == "apartment":
        built_area = area

    rooms = _number(item.get("numberOfRooms"))
    amenities: list[str] = []
    for feature in (
        item.get("amenityFeature", []) if isinstance(item.get("amenityFeature"), list) else []
    ):
        if isinstance(feature, dict) and feature.get("value") is True:
            key = _AMENITIES.get(str(feature.get("name")))
            if key:
                amenities.append(key)

    owner_name, seller_type = _seller(parser, all_text)
    province = next((x for x in breadcrumbs if "خراسان" in x), None)
    city = address.get("addressRegion") if isinstance(address, dict) else None
    district = address.get("addressLocality") if isinstance(address, dict) else None
    if not city:
        city = next((x for x in breadcrumbs if x == "مشهد"), None)
    if city != "مشهد":
        return OutOfScopeListing(
            source="sheypoor",
            external_id=external_id,
            url=url,
            reason="outside_mashhad_scope",
        )

    raw: dict[str, Any] = {
        "external_id": external_id,
        "url": url,
        "title": str(title)[:255] if title else None,
        "owner_name": owner_name,
        "seller_type": seller_type,
        "province_name": province,
        "city_name": city,
        "location_raw": ", ".join(x for x in (province, city, district) if x),
        "district": district,
        "deal_type": deal_type,
        "property_types": [property_type] if property_type else [],
        "land_area_m2": land_area,
        "built_area_m2": built_area,
        "rooms": rooms,
        # Building age is not the same as a verified construction year.
        "amenities": amenities,
        "price_total": price,
        "price_status": "numeric" if price else "unknown",
    }
    observed_fields = {
        "url",
        "deal_type",
        "seller_type",
        "price_status",
    }
    if title:
        observed_fields.add("title")
    if owner_name:
        observed_fields.add("owner_name")
    if province:
        observed_fields.add("province_name")
    if city:
        observed_fields.add("city_name")
    if district:
        observed_fields.add("district")
    if raw["location_raw"]:
        observed_fields.add("location_raw")
    if property_type:
        observed_fields.add("property_types")
    if area is not None and land_area is not None:
        observed_fields.add("land_area_m2")
    if built_area is not None:
        observed_fields.add("built_area_m2")
    if rooms is not None:
        observed_fields.add("rooms")
    if isinstance(item.get("amenityFeature"), list):
        observed_fields.add("amenities")
    if offer.get("price") is not None:
        observed_fields.add("price_total")
    raw["observed_fields"] = sorted(observed_fields)
    evidence: list[dict[str, Any]] = []
    for field_name in (
        "title",
        "deal_type",
        "property_types",
        "land_area_m2",
        "built_area_m2",
        "rooms",
        "amenities",
        "price_total",
        "seller_type",
        "owner_name",
        "district",
    ):
        value = raw.get(field_name)
        if value is not None and value != []:
            evidence.append(
                {
                    "field_name": field_name,
                    "value": value,
                    "source_section": "json_ld"
                    if field_name not in {"seller_type", "owner_name"}
                    else "seller_card_or_public_text",
                    "extraction_method": "structured_data"
                    if field_name not in {"seller_type", "owner_name"}
                    else "conservative_rule",
                    "confidence": 0.95 if field_name not in {"seller_type", "owner_name"} else 0.55,
                }
            )
    raw["field_evidence"] = evidence
    return raw


def parse_detail_html(html: str, url: str) -> dict[str, Any] | None:
    """Backward-compatible parser API; out-of-scope ads are represented as None."""
    observation = parse_detail_observation(html, url)
    return observation if isinstance(observation, dict) else None
