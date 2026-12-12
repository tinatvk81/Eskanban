"""Offline parser for public Divar HTML pages.

The saved pages embed the rendered post data in ``window.__PRELOADED_STATE__``
(protobuf-like widget payloads under ``currentPost.post.sections``) plus one
JSON-LD block. This module reads both, but only the state widgets carry the
fields we need (deposit/rent, floor, build year, seller card), so the JSON-LD
block is used only for category-page discovery.

This module has no network or database dependency. It deliberately ignores
image URLs and never returns full ad descriptions or unmasked phone numbers.
"""

from __future__ import annotations

import json
import re
from html import unescape
from html.parser import HTMLParser
from typing import Any
from urllib.parse import quote, urljoin, urlparse

from app.ingest.contracts import FetchDegraded, OutOfScopeListing

BASE_URL = "https://divar.ir"
# Must stay identical to app/domain/listing_urls.py::_DIVAR_TOKEN_RE so that an ad
# added by hand and the same ad found by the crawler share one row (tests assert this).
_DIVAR_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{4,64}")
_DETAIL_PATH_RE = re.compile(r"/v/[^/]+/[A-Za-z0-9_-]{4,64}/?$")
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_STATE_MARKER = "window.__PRELOADED_STATE__"
_SHORT_TERM_SLUG_FRAGMENT = "short-term"
_SHORT_TERM_TERMS = (
    "اجاره کوتاه مدت",
    "اجاره روزانه",
    "اقامتگاه",
    "سوئیت",
    "سوییت",
    "سویت",
    "روزانه",
    "شبانه",
    "ساعتی",
    "suite",
)
_AGENCY_MARKERS = ("مشاور املاک",)
# Category slug -> property vocabulary key. Unmapped slugs keep property_types empty.
_CATEGORY_PROPERTY_TYPES = {
    "apartment-sell": "apartment",
    "apartment-rent": "apartment",
    "villa-sell": "villa",
    "villa-rent": "villa",
    "old-house-sell": "old_house",
    "land-sell": "land",
    "commercial-sell": "commercial_office",
    "commercial-rent": "commercial_office",
    "office-sell": "office",
    "office-rent": "office",
    "shop-sell": "shop",
    "shop-rent": "shop",
    "industry-agriculture-business-sell": "land",
    "industry-agriculture-business-rent": "land",
}
# Subtype text (نوع ملک row / category words) refining land-ish categories.
_SUBTYPE_PROPERTY_TYPES = (
    ("سوله", "workshop"),
    ("کارگاه", "workshop"),
    ("صنعتی", "industrial"),
    ("کشاورزی", "garden"),
    ("باغ", "garden"),
    ("کلنگی", "demolishable"),
    ("خانه قدیمی", "old_house"),
    ("زمین", "land"),
    ("مغازه", "shop"),
    ("دفتر", "office"),
    ("اداری", "office"),
    ("تجاری", "commercial_office"),
    ("آپارتمان", "apartment"),
    ("اپارتمان", "apartment"),
    ("ویلا", "villa"),
    ("ویلایی", "villa"),
    ("آموزشی", "educational"),
)
_AMENITY_TITLES = {
    "آسانسور": "elevator",
    "پارکینگ": "parking",
    "انباری": "storage",
    "بالکن": "balcony",
    "حیاط": "yard",
    "روف گاردن": "roof_garden",
    "استخر": "pool",
    "سونا": "sauna",
    "جکوزی": "jacuzzi",
    "سالن ورزش": "gym",
    "لابی": "lobby",
    "نگهبانی": "security",
    "منزل سرایدار": "caretaker",
    "پکیج": "package_heating",
    "رادیاتور": "radiator",
    "کولر گازی": "split_ac",
    "کولر آبی": "evaporative_cooler",
    "فن کویل": "fan_coil",
    "چیلر": "chiller",
    "کمد دیواری": "built_in_wardrobe",
    "درب ضدسرقت": "anti_theft_door",
    "پنجره دوجداره": "double_glazed",
    "حمام مستر": "master_bath",
    "آشپزخانه اپن": "open_kitchen",
    "بازسازی‌شده": "renovated",
    "نوساز": "new_build",
    "کلید نخورده": "unused",
}
_JALALI_MONTHS = {
    "فروردین": 1,
    "اردیبهشت": 2,
    "خرداد": 3,
    "تیر": 4,
    "مرداد": 5,
    "شهریور": 6,
    "مهر": 7,
    "آبان": 8,
    "آذر": 9,
    "دی": 10,
    "بهمن": 11,
    "اسفند": 12,
}
_POSTED_RE = re.compile(r"انتشار آگهی:\s*([۰-۹0-9]+)\s+([آ-ی]+)\s+([۰-۹0-9]+)")


def _digits_only(value: str) -> int | None:
    digits = re.sub(r"[^0-9]", "", value.translate(_PERSIAN_DIGITS))
    return int(digits) if digits else None


def _money_value(text: str) -> int | None:
    """Parse «‏۱,۰۰۰,۰۰۰ تومان» style row values; توافقی and empty become None."""
    return _digits_only(text.replace("تومان", ""))


def _jalali_to_gregorian(jy: int, jm: int, jd: int) -> tuple[int, int, int]:
    """Standard Jalali -> Gregorian conversion (no external dependency).

    Verified against the real ad pages' own dates: 1405-08-30 = 2026-11-21,
    1405-09-03 = 2026-11-24, 1405-09-04 = 2026-11-25, 1400-01-01 = 2021-03-21.
    """
    year = jy + 1595
    days = -355668 + (365 * year) + ((year // 33) * 8) + (((year % 33) + 3) // 4) + jd
    days += (jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
    lengths = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    for length in lengths:
        if gd <= length:
            break
        gd -= length
        gm += 1
    return gy, gm + 1, gd


def jalali_posted_to_iso(text: str) -> str | None:
    """Convert «انتشار آگهی: ۴ آذر ۱۴۰۵، ۲۲:۳۷» into an ISO date string."""
    match = _POSTED_RE.search(text)
    if not match:
        return None
    day = _digits_only(match.group(1))
    month = _JALALI_MONTHS.get(match.group(2))
    year = _digits_only(match.group(3))
    if day is None or month is None or year is None:
        return None
    gy, gm, gd = _jalali_to_gregorian(year, month, day)
    return f"{gy:04d}-{gm:02d}-{gd:02d}"


class _PageParser(HTMLParser):
    """Collect JSON-LD blocks and inline script bodies (state JSON)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: list[str] = []
        self.json_ld_blocks: list[str] = []
        self._in_script = False
        self._script_type: str | None = None
        self._script_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script":
            self._in_script = True
            self._script_type = dict(attrs).get("type")
            self._script_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag != "script" or not self._in_script:
            return
        body = "".join(self._script_parts)
        if self._script_type == "application/ld+json":
            self.json_ld_blocks.append(body)
        elif _STATE_MARKER in body:
            self.scripts.append(body)
        self._in_script = False
        self._script_type = None
        self._script_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_parts.append(data)


def _load_page(html: str) -> _PageParser:
    parser = _PageParser()
    parser.feed(html)
    return parser


def _preloaded_state(parser: _PageParser) -> dict[str, Any] | None:
    for body in parser.scripts:
        text = unescape(body)
        index = text.find(_STATE_MARKER)
        if index < 0:
            continue
        tail = text[index + len(_STATE_MARKER) :].lstrip()
        if tail.startswith("="):
            tail = tail[1:].lstrip()
        try:
            value, _ = json.JSONDecoder().raw_decode(tail)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(value, dict):
            return value
    return None


def _jsonld_urls(parser: _PageParser) -> list[dict[str, str]]:
    """Ad URLs from the category page's JSON-LD list (discovery source)."""
    found: dict[str, str] = {}
    for raw in parser.json_ld_blocks:
        try:
            value = json.loads(unescape(raw))
        except (json.JSONDecodeError, ValueError):
            continue
        items = value if isinstance(value, list) else [value]
        for item in items:
            if not isinstance(item, dict):
                continue
            url = item.get("url")
            if not isinstance(url, str):
                continue
            parsed = urlparse(url)
            if parsed.hostname != "divar.ir" or not _DETAIL_PATH_RE.fullmatch(parsed.path):
                continue
            external_id = external_id_from_path(parsed.path)
            if external_id:
                found.setdefault(external_id, urljoin(BASE_URL, parsed.path))
    return [{"external_id": key, "url": value} for key, value in found.items()]


def external_id_from_path(path: str) -> str | None:
    # /v/<slug>/<token> = three non-empty segments (v, slug, token).
    parts = [part for part in path.split("/") if part]
    if len(parts) != 3 or parts[0] != "v":
        return None
    return parts[-1] if _DIVAR_TOKEN_RE.fullmatch(parts[-1]) else None


def parse_category_html(html: str, base_url: str = BASE_URL) -> list[dict[str, str]]:
    """Return unique public listing URLs/IDs from a category page; no network calls."""
    parser = _load_page(html)
    return _jsonld_urls(parser)


def _iter_widgets(value: Any) -> list[tuple[str, dict[str, Any]]]:
    """Flatten sections/widget payloads, including nested modal widget lists.

    Real state nodes are wrappers (``widgetType`` + ``dto``) or flat widget
    payloads (``widget_type`` + ``data``); ``dto`` holds the payload.
    """
    widgets: list[tuple[str, dict[str, Any]]] = []

    def _walk(node: Any) -> None:
        if isinstance(node, list):
            for child in node:
                _walk(child)
            return
        if not isinstance(node, dict):
            return
        dto = node.get("dto")
        if isinstance(dto, dict):
            _walk(dto)
            return
        widget_type = node.get("widget_type") or node.get("widgetType")
        data = node.get("data")
        if isinstance(data, dict):
            if isinstance(widget_type, str):
                widgets.append((widget_type, data))
            _walk(data.get("widget_list"))
            modal = data.get("modal_page")
            if isinstance(modal, dict):
                _walk(modal.get("widget_list"))
            return
        for child in node.values():
            _walk(child)

    _walk(value)
    return widgets


def _walk_all_strings(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for child in value.values():
            found.extend(_walk_all_strings(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_walk_all_strings(child))
    elif isinstance(value, str):
        found.append(value)
    return found


def _collect_category_slugs(post: dict[str, Any]) -> list[str]:
    """Category slugs from seo.breadcrumbs searchData.formData.category.str.value."""
    slugs: list[str] = []

    def _find_categories(node: Any) -> None:
        if isinstance(node, dict):
            category = node.get("category")
            if isinstance(category, dict):
                str_value = category.get("str")
                if isinstance(str_value, dict) and isinstance(str_value.get("value"), str):
                    slugs.append(str_value["value"])
            for child in node.values():
                _find_categories(child)
        elif isinstance(node, list):
            for child in node:
                _find_categories(child)

    _find_categories(post.get("seo", {}).get("breadcrumbs", []))
    if not slugs:
        fraud = post.get("sections", {}).get("FRAUD", [])
        _find_categories(fraud)
    return slugs


def _pick_category_slug(slugs: list[str]) -> str | None:
    """Most specific category: the last one that is not the generic root."""
    for slug in reversed(slugs):
        if slug and slug != "real-estate":
            return slug
    return None


def _normalize_match_text(value: str) -> str:
    """Normalize Persian/Arabic spelling and spacing for conservative text rules."""
    value = value.translate(str.maketrans({"ي": "ی", "ك": "ک", "ۀ": "ه"}))
    value = re.sub(r"[\u064b-\u065f\u0670]", "", value)
    value = value.replace("\u200c", " ").replace("\u200f", " ")
    return re.sub(r"\s+", " ", value).strip().casefold()


def _is_short_term_listing(slug: str | None, text: str) -> bool:
    normalized = _normalize_match_text(text)
    if slug and _SHORT_TERM_SLUG_FRAGMENT in _normalize_match_text(slug):
        return True

    for term in _SHORT_TERM_TERMS:
        if term == "suite":
            if re.search(r"\bsuites?\b", normalized):
                return True
        elif _normalize_match_text(term) in normalized:
            return True
    return False


def _subtype_property_type(subtype_text: str, fallback: str | None) -> str | None:
    normalized = _normalize_match_text(subtype_text)
    for needle, key in _SUBTYPE_PROPERTY_TYPES:
        if _normalize_match_text(needle) in normalized:
            return key
    return fallback


def _parse_floor(value: str) -> tuple[int | None, int | None]:
    normalized = value.translate(_PERSIAN_DIGITS).strip()
    ranged = re.fullmatch(r"(\d+)\s*از\s*(\d+)", normalized)
    if ranged:
        return int(ranged.group(1)), int(ranged.group(2))
    if "همکف" in normalized or normalized == "0":
        return 0, None
    if "زیرزمین" in normalized:
        return -1, None
    floor = _digits_only(normalized)
    return (floor, None) if floor is not None else (None, None)


def parse_detail_observation(
    html: str, url: str
) -> dict[str, Any] | OutOfScopeListing | FetchDegraded | None:
    """Parse an in-scope ad or explicitly identify a known out-of-scope ad."""
    parser = _load_page(html)
    state = _preloaded_state(parser)
    if not state:
        return None
    post = (state.get("currentPost") or {}).get("post") or {}

    # Divar occasionally serves an empty SSR "shell" for a detail URL instead
    # of real post data -- observed as token=="" with no city and no sections,
    # correlated with having already fetched a couple of detail pages in the
    # same run (anti-bot rate limiting, not a parser bug). Treat this as a
    # degraded fetch to retry next cycle, never as a confirmed removal.
    if post.get("token") == "" and not post.get("city"):
        degraded_id = external_id_from_path(urlparse(url).path)
        if degraded_id:
            return FetchDegraded(source="divar", external_id=degraded_id, url=url)
        return None

    token = post.get("token")
    if not isinstance(token, str) or not _DIVAR_TOKEN_RE.fullmatch(token):
        token = external_id_from_path(urlparse(url).path)
    if not token:
        return None

    city = post.get("city") or {}
    city_slug = city.get("slug")
    if isinstance(city_slug, str) and city_slug != "mashhad":
        return OutOfScopeListing(
            source="divar", external_id=token, url=url, reason="out_of_scope_city"
        )

    web_info = (post.get("seo") or {}).get("webInfo") or {}
    category_persian = str(web_info.get("category_slug_persian") or "")
    slug = _pick_category_slug(_collect_category_slugs(post))

    title_value = web_info.get("title")
    listing_title = title_value.strip() if isinstance(title_value, str) else ""
    all_widget_text = " ".join(_walk_all_strings(post.get("sections", {})))
    haystack = " ".join((category_persian, slug or "", listing_title, all_widget_text))

    # Check title and visible structured widgets as well as category metadata.
    # Divar sometimes labels a suite as an ordinary residential rental.
    if _is_short_term_listing(slug, haystack):
        return OutOfScopeListing(
            source="divar", external_id=token, url=url, reason="short_term_rental"
        )

    # A record without a usable title is not safe to import as a property listing.
    if not listing_title:
        return None

    if slug and slug.endswith("-sell"):
        deal_type = "presale" if slug == "construction-sell" else "sale"
    elif slug and slug.endswith("-rent"):
        deal_type = "rent"
    else:
        return None

    property_type = _CATEGORY_PROPERTY_TYPES.get(slug)
    amenities: list[str] = []
    custom_amenities: list[str] = []
    built_area = land_area = None
    rooms = floor = total_floors = build_year = None
    price_total = price_per_m2 = deposit = monthly_rent = None
    price_status: str | None = None
    price_note: str | None = None
    subtype_text = ""
    posted_text = ""

    for widget_type, data in _iter_widgets(post.get("sections", {})):
        if widget_type == "GROUP_INFO_ROW":
            for item in data.get("items", []) or []:
                field_title, value = str(item.get("title") or ""), str(item.get("value") or "")
                if "متراژ" in field_title and "زمین" in field_title:
                    land_area = _money_value(value)
                elif field_title == "متراژ":
                    if property_type in {"land", "garden"}:
                        land_area = _money_value(value)
                    else:
                        built_area = _money_value(value)
                elif field_title in {"ساخت", "سال"}:
                    build_year = _money_value(value)
                elif field_title == "اتاق":
                    rooms = 0 if "بدون" in value else _money_value(value)
        elif widget_type == "UNEXPANDABLE_ROW":
            field_title, value = str(data.get("title") or ""), str(data.get("value") or "")
            if "قیمت" in field_title and "توافقی" in value:
                price_status = "negotiable"
            elif field_title == "ودیعه":
                deposit = _money_value(value)
            elif field_title in {"اجارهٔ ماهانه", "اجاره ماهانه"}:
                monthly_rent = _money_value(value)
            elif field_title == "قیمت کل":
                price_total = _money_value(value)
            elif field_title == "قیمت هر متر":
                price_per_m2 = _money_value(value)
            elif field_title == "طبقه":
                floor, total_floors = _parse_floor(value)
            elif field_title == "نوع ملک":
                subtype_text = value
            elif field_title == "ودیعه و اجاره" and "غیر قابل تبدیل" in value:
                price_note = "ودیعه و اجاره غیر قابل تبدیل"
            elif "قیمت" in field_title and "توافقی" in value:
                price_status = "negotiable"
        elif widget_type == "GROUP_FEATURE_ROW":
            for item in data.get("items", []) or []:
                if item.get("available") is not True:
                    continue
                field_title = str(item.get("title") or "")
                key = _AMENITY_TITLES.get(field_title)
                if key:
                    amenities.append(key)
                elif field_title:
                    custom_amenities.append(field_title)
        elif widget_type == "FEATURE_ROW":
            field_title = str(data.get("title") or "")
            if field_title:
                key = _AMENITY_TITLES.get(field_title)
                if key and key not in amenities:
                    amenities.append(key)
                elif field_title not in custom_amenities:
                    custom_amenities.append(field_title)
        elif widget_type == "DESCRIPTION_ROW":
            text = str(data.get("text") or "")
            if "انتشار آگهی" in text:
                posted_text = text

    if subtype_text:
        property_type = _subtype_property_type(subtype_text, property_type)

    # Generic residential categories do not identify apartment vs villa.
    # Use the title only when it contains an explicit property-type term.
    if not property_type:
        property_type = _subtype_property_type(listing_title, None)

    prices = [price_total, price_per_m2, deposit, monthly_rent]
    if any(value is not None for value in prices):
        price_status = "numeric" if price_status is None else price_status
    elif price_status is None:
        price_status = "unknown"

    seller_type = (
        "agency" if any(marker in all_widget_text for marker in _AGENCY_MARKERS) else "unknown"
    )

    city_name = city.get("name") if isinstance(city.get("name"), str) else None
    district = web_info.get("district_persian")
    district = district if isinstance(district, str) else None
    posted_at = jalali_posted_to_iso(posted_text)

    raw: dict[str, Any] = {
        "external_id": token,
        "url": url,
        "title": listing_title[:255],
        "owner_name": None,
        "owner_phone": None,
        "seller_type": seller_type,
        "province_name": "خراسان رضوی" if city_slug == "mashhad" else None,
        "city_name": city_name,
        "location_raw": ", ".join(x for x in (city_name, district) if x),
        "district": district,
        "deal_type": deal_type,
        "property_types": [property_type] if property_type else [],
        "land_area_m2": land_area,
        "built_area_m2": built_area,
        "rooms": rooms,
        "floor": floor,
        "total_floors": total_floors,
        "build_year": build_year,
        "amenities": amenities,
        "custom_amenities": custom_amenities,
        "price_total": price_total,
        "price_per_m2": price_per_m2,
        "deposit": deposit,
        "monthly_rent": monthly_rent,
        "price_status": price_status,
        "price_note": price_note,
        "posted_at": posted_at,
    }
    observed_fields = {
        "url",
        "deal_type",
        "seller_type",
        "price_status",
    }
    for key in (
        "title",
        "city_name",
        "district",
        "location_raw",
        "province_name",
        "property_types",
        "land_area_m2",
        "built_area_m2",
        "rooms",
        "floor",
        "total_floors",
        "build_year",
        "amenities",
        "custom_amenities",
        "price_total",
        "price_per_m2",
        "deposit",
        "monthly_rent",
        "price_note",
        "posted_at",
    ):
        value = raw[key]
        if value is not None and value != [] and value != ():
            observed_fields.add(key)
    raw["observed_fields"] = sorted(observed_fields)

    evidence: list[dict[str, Any]] = []
    _SECTION_NAMES = {
        "deposit": "divar_list_data_row",
        "monthly_rent": "divar_list_data_row",
        "price_total": "divar_list_data_row",
        "price_per_m2": "divar_list_data_row",
        "floor": "divar_list_data_row",
        "total_floors": "divar_list_data_row",
        "rooms": "divar_group_info_row",
        "built_area_m2": "divar_group_info_row",
        "land_area_m2": "divar_group_info_row",
        "build_year": "divar_group_info_row",
        "amenities": "divar_feature_rows",
        "custom_amenities": "divar_feature_rows",
        "property_types": "divar_category_and_subtype",
        "posted_at": "divar_title_section",
        "seller_type": "divar_seller_card",
    }
    for field_name, section in _SECTION_NAMES.items():
        value = raw.get(field_name)
        if value is None or value == [] or value == ():
            continue
        evidence.append(
            {
                "field_name": field_name,
                "value": value,
                "source_section": section,
                "extraction_method": "conservative_rule"
                if field_name == "seller_type"
                else "structured_state",
                "confidence": 0.55 if field_name == "seller_type" else 0.9,
            }
        )
    raw["field_evidence"] = evidence
    return raw


def parse_detail_html(html: str, url: str) -> dict[str, Any] | None:
    """Backward-compatible parser API; out-of-scope ads are represented as None."""
    observation = parse_detail_observation(html, url)
    return observation if isinstance(observation, dict) else None


def quoted_divar_url(url: str) -> str:
    """Percent-encode a divar.ir /v/ path for a plain HTTP request."""
    parsed = urlparse(url)
    path = quote(parsed.path, safe="/")
    return f"{BASE_URL}{path}"
