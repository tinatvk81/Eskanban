"""HTTP client and JSON parser for 2nabsh.com (source key: "nabsh2").

Site layout (discovered 2026-12-25 from 3 real pages the user provided;
NOT yet verified live from this environment -- see the two UNVERIFIED
notes below and confirm before trusting fetch_listings() in production):

- The site is a server-side-rendered Next.js app. Every page (listing or
  detail) embeds a <script id="__NEXT_DATA__" type="application/json">
  block with the full page data as clean JSON -- no HTML-regex scraping
  needed (unlike sesooot.ir).
- Ad detail page:   GET /<city-segment>/<deal-category-segment>/<district-
                     segment>/p-<32-hex-slug>-<seo-suffix>
                     -> props.pageProps.ssrProperty (one item, full shape)
- Listing page:      GET /<city-segment>/<deal-category-segment>[/<district>]
                     -> props.pageProps.ssrProperties.properties (array of
                        items, same shape as ssrProperty minus a couple of
                        detail-only keys) + .total + .last_route
- CONFIRMED (2026-12-25, real curl from the user's machine): the real
                     backend lives on a separate host, api.2nabsh.com (NOT
                     www.2nabsh.com, which is what returned the earlier
                     404). Two working calls, same two headers on both:
                       GET https://api.2nabsh.com/v1/properties/<id>/get
                         -> {"property": {...}}  (same shape as ssrProperty)
                       GET https://api.2nabsh.com/search/v1/properties
                           ?page=1&city_id=207&deal_type=sale
                           &types[]=apartment&exclude_archived=1
                         -> {"properties": [...], "total": N, ...}
                     Both worked with just these headers -- no cookies
                     needed: client-token (seen value "598eec18374b5",
                     identical across the user's unrelated page loads, so
                     likely a fixed app-wide token rather than a per-
                     session secret) and session (seen value equal to the
                     browser's `fingerprint` cookie, a random id -- this
                     connector generates its own random one at import time;
                     unconfirmed whether the backend validates this value
                     at all beyond "looks like a 32-hex string").
- CONFIRMED (2026-12-25, real curl): the public short-link redirect works:
                     GET /s/<short_link> -> 301 to the full canonical ad
                     URL. (/properties/show?id=<id> and a bare /<short_link>
                     both 301 to the homepage instead -- those do NOT work.)
                     build_detail_url_guess() below uses the confirmed form.
- City scope: city_id == 207 identifies Mashhad (confirmed directly in the
  fixtures' ssrFilterOptionsByCity.cities list, label "مشهد").
- Phone numbers are MASKED on both listing and detail pages (e.g.
  "0915xxx6957"). The real number is not present in any fixture; capturing
  it would need a separate (unknown) endpoint. See owner_phone_masked.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from typing import Iterator

BASE_URL = "https://www.2nabsh.com"
API_BASE_URL = "https://api.2nabsh.com"  # confirmed real backend, see module docstring
SEARCH_API_PATH = "/search/v1/properties"
DETAIL_API_PATH = "/v1/properties/{id}/get"
IMAGE_BASE_URL = "https://files.2nabsh.com/media/properties"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

# Seen identically across the user's unrelated page loads -- looks like a
# fixed app-wide token, not a per-session secret (see module docstring).
API_CLIENT_TOKEN = "598eec18374b5"

# A stable per-process identifier, generated once, sent as the "session"
# header on every api.2nabsh.com call. The real site sends its browser
# `fingerprint` cookie value here; using our own random one worked in
# testing, but this is unconfirmed as a long-term guarantee -- if
# api.2nabsh.com ever starts rejecting requests, this is the first header
# to re-examine.
API_SESSION_TOKEN = uuid.uuid4().hex


def _api_headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "fa,en;q=0.8",
        "client-token": API_CLIENT_TOKEN,
        "session": API_SESSION_TOKEN,
        "origin": BASE_URL,
        "referer": f"{BASE_URL}/",
    }

CITY_ID_MASHHAD = 207
CITY_NAME_MASHHAD = "مشهد"

# From ssrFilterOptionsByCity.deal_type.options in the fixtures.
DEAL_TYPES: tuple[str, ...] = (
    "sale", "rent", "mortgage", "pre_sale", "exchange", "participation",
)

# From ssrFilterOptionsByCity.types.options. Only "apartment" was ever
# observed as a real per-item `type` value in the fixtures; the rest are
# the filter *option* values (confidence ~60% they match the per-item
# `type` field verbatim -- "house.villa" and "land.old_house" in
# particular look like grouped UI options, not raw per-item values).
PROPERTY_TYPE_FILTER_VALUES: tuple[str, ...] = (
    "apartment", "house.villa", "land.old_house", "garden", "office",
    "commercial", "residential_complex", "apartment_hotel", "hotel",
    "factory", "realestate",
)

# 2nabsh facility tokens (raw) -> this project's amenities vocabulary.
# Anything not in this map is preserved under custom_amenities instead of
# being dropped (mirrors sesooot's "don't drop unknown data" approach).
_FACILITY_TO_AMENITY: dict[str, str] = {
    "elevator": "elevator",
    "parking": "parking",
    "warehouse": "storage",
}

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


# --------------------------------------------------------------------------
# Low-level HTTP (stdlib only, matching sesooot.py's _request style)
# --------------------------------------------------------------------------


def _request(
    url: str, timeout: float = 20.0, extra_headers: dict[str, str] | None = None
) -> str:
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "fa,en;q=0.8",
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def build_search_url(
    page: int = 1,
    city_id: int = CITY_ID_MASHHAD,
    deal_type: str | None = None,
    types: tuple[str, ...] | None = None,
    district_id: int | None = None,
    exclude_archived: bool = True,
) -> str:
    """CONFIRMED (2026-12-25, real curl): targets api.2nabsh.com, the real
    backend host -- see module docstring."""
    params: list[tuple[str, str]] = [("page", str(page)), ("city_id", str(city_id))]
    if deal_type:
        params.append(("deal_type", deal_type))
    for t in types or ():
        params.append(("types[]", t))
    if district_id:
        params.append(("district_id[]", str(district_id)))
    if exclude_archived:
        params.append(("exclude_archived", "1"))
    return f"{API_BASE_URL}{SEARCH_API_PATH}?{urllib.parse.urlencode(params)}"


def extract_next_data(html: str) -> dict:
    m = _NEXT_DATA_RE.search(html)
    if not m:
        raise ValueError(
            "__NEXT_DATA__ block not found (page shape changed, or this is "
            "not a 2nabsh Next.js page / was served an error page)"
        )
    return json.loads(m.group(1))


# --------------------------------------------------------------------------
# Item (card / detail -- same JSON shape in both places) parsing
# --------------------------------------------------------------------------


@dataclass
class AdDetail:
    """One 2nabsh property item, normalized. Populated from either a
    listing-page card or a detail-page ssrProperty -- both are the same
    JSON shape (the detail page additionally carries `description`)."""

    id: int
    slug: str
    title: str
    type_raw: str | None
    deal_type_raw: str | None
    city_id: int | None
    city_name: str | None
    district_id: int | None
    district_name_raw: str | None
    street: str | None
    latitude: float | None
    longitude: float | None
    price: int | None
    price_per_meter: int | None
    mortgage: int | None          # رهن (توافقی / قابل تبدیل)
    rent: int | None              # اجاره ماهانه
    guarantee: int | None         # ودیعه
    land_area_m2: int | None
    built_area_m2: int | None     # زیربنا (infrastructure_area)
    rooms: int | None             # تعداد خواب (bedroom_count)
    floor: int | None
    total_floors: int | None      # floor_count
    age_years: int | None
    build_year: int | None        # derived: created_at_jalali.year - age_years
    ownership_dang: int | None    # features.dengue (0-6)
    deed_raw: str | None          # features.deed, e.g. "owner"
    direction_raw: str | None     # features.position, e.g. "north"
    facilities_raw: tuple[str, ...]
    registered_by_raw: str | None  # e.g. "realtor" / "owner"
    status: str | None
    archived: bool | None
    description: str | None
    created_at_unix: int | None
    created_at_jalali: str | None
    owner_name: str | None         # only when registered_by == "owner"
    owner_phone_masked: str | None  # MASKED, e.g. "0915xxx6957" -- not usable as-is
    agency_name: str | None
    agency_phone_masked: str | None
    short_link: str | None
    images: tuple[str, ...]
    raw: dict = field(default_factory=dict, repr=False)


def _safe_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_item(raw: dict) -> AdDetail:
    features = raw.get("features") or {}
    contact = raw.get("contact_info") or {}
    location = raw.get("location") or {}
    media = raw.get("media") or []
    pid = raw.get("id")

    images = tuple(
        f"{IMAGE_BASE_URL}/{pid}/{item['file_name']}"
        for item in sorted(media, key=lambda m: m.get("ordering") or 0)
        if item.get("file_name")
    )

    registered_by = raw.get("registered_by")
    if registered_by == "owner":
        owner_name = contact.get("name")
        owner_phone = contact.get("phone1")
    else:
        # Agency/realtor-posted: the person's name/phone live under the
        # realtor_* keys instead of name/phone1.
        owner_name = contact.get("realtor_name")
        owner_phone = contact.get("realtor_phone1")

    age = _safe_int(features.get("age"))
    created_jalali = raw.get("created_at_jalali")
    build_year = None
    if age is not None and created_jalali:
        # ASSUMPTION (confidence ~70%): "age" is relative to the ad's own
        # creation year, not to "today". Reasonable for a static snapshot,
        # but not confirmed against a second ad with a non-zero age.
        try:
            ref_year = int(created_jalali.split("/")[0])
            build_year = ref_year - age
        except (ValueError, IndexError):
            build_year = None

    return AdDetail(
        id=pid,
        slug=raw.get("slug") or "",
        title=raw.get("title") or "",
        type_raw=raw.get("type"),
        deal_type_raw=raw.get("deal_type"),
        city_id=raw.get("city_id"),
        city_name=raw.get("city_name"),
        district_id=raw.get("district_id"),
        district_name_raw=raw.get("district_name"),
        street=raw.get("street"),
        latitude=location.get("latitude"),
        longitude=location.get("longitude"),
        price=raw.get("price"),
        price_per_meter=raw.get("price_per_meter"),
        mortgage=raw.get("mortgage"),
        rent=raw.get("rent"),
        guarantee=raw.get("guarantee"),
        land_area_m2=features.get("land_area") or raw.get("land_area"),
        built_area_m2=features.get("infrastructure_area") or raw.get("infrastructure_area"),
        rooms=features.get("bedroom_count"),
        floor=_safe_int(features.get("floor")),
        total_floors=features.get("floor_count"),
        age_years=age,
        build_year=build_year,
        ownership_dang=features.get("dengue"),
        deed_raw=features.get("deed"),
        direction_raw=features.get("position") or raw.get("position"),
        facilities_raw=tuple(raw.get("facilities") or ()),
        registered_by_raw=registered_by,
        status=raw.get("status"),
        archived=raw.get("archived"),
        description=raw.get("description") or None,
        created_at_unix=raw.get("created_at"),
        created_at_jalali=created_jalali,
        owner_name=owner_name,
        owner_phone_masked=owner_phone,
        agency_name=contact.get("agency_name"),
        agency_phone_masked=contact.get("agency_phone1"),
        short_link=raw.get("short_link"),
        images=images,
        raw=raw,
    )


def amenity_tokens(facilities_raw: tuple[str, ...]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Split raw facility tokens into (known_amenities, custom_amenities)."""
    known: list[str] = []
    custom: list[str] = []
    for token in facilities_raw:
        mapped = _FACILITY_TO_AMENITY.get(token)
        (known if mapped else custom).append(mapped or token)
    return tuple(known), tuple(custom)


# --------------------------------------------------------------------------
# Detail page (fetch_by_url path)
# --------------------------------------------------------------------------


def fetch_ad_detail_by_url(url: str, timeout: float = 20.0) -> AdDetail:
    """Fetch any 2nabsh ad detail URL exactly as pasted and parse it.

    Unlike sesooot (which needs a code+slug pair reconstructed into a
    canonical URL), 2nabsh pages are self-describing JSON, so we simply GET
    whatever URL was given and read props.pageProps.ssrProperty. No URL
    parsing/reconstruction needed for this path.
    """
    html = _request(url, timeout=timeout)
    data = extract_next_data(html)
    prop = (data.get("props") or {}).get("pageProps", {}).get("ssrProperty")
    if not prop:
        raise ValueError(
            f"page has no pageProps.ssrProperty (not an ad detail page, or "
            f"served an error/redirect page): {url!r}"
        )
    return parse_item(prop)


# --------------------------------------------------------------------------
# Listing search (fetch_listings path) -- UNVERIFIED, see module docstring
# --------------------------------------------------------------------------


def fetch_search_page(
    page: int,
    city_id: int = CITY_ID_MASHHAD,
    deal_type: str | None = None,
    types: tuple[str, ...] | None = None,
    district_id: int | None = None,
    timeout: float = 20.0,
) -> dict:
    """One page of api.2nabsh.com/search/v1/properties. CONFIRMED
    (2026-12-25, real curl) to return {"properties": [...], "total": N,
    ...} -- see module docstring."""
    url = build_search_url(
        page=page, city_id=city_id, deal_type=deal_type, types=types,
        district_id=district_id,
    )
    body = _request(url, timeout=timeout, extra_headers=_api_headers())
    return json.loads(body)


def fetch_property_by_id(property_id: int, timeout: float = 20.0) -> AdDetail:
    """CONFIRMED (2026-12-25, real curl): direct JSON fetch by numeric id,
    much cheaper than fetch_ad_detail_by_url's full-page-plus-NEXT_DATA
    parse. Not yet wired into the connector (fetch_by_url still uses the
    page-URL path, which is needed anyway to resolve a pasted URL to an
    id) -- kept here for a future optimization once a URL-to-id resolver
    exists (candidate: the /v1/links/check endpoint seen via turbu/getData,
    not yet tested)."""
    url = f"{API_BASE_URL}{DETAIL_API_PATH.format(id=property_id)}"
    body = _request(url, timeout=timeout, extra_headers=_api_headers())
    data = json.loads(body)
    prop = data.get("property")
    if not prop:
        raise ValueError(f"no 'property' key in response for id={property_id}")
    return parse_item(prop)


def iter_city_items(
    city_id: int = CITY_ID_MASHHAD,
    deal_types: tuple[str, ...] = DEAL_TYPES,
    property_types: tuple[str, ...] = PROPERTY_TYPE_FILTER_VALUES,
    max_pages_per_combo: int = 200,
    request_delay: float = 0.8,
    timeout: float = 20.0,
) -> Iterator[AdDetail]:
    """Every item for one city, across every deal_type x type combination.

    No keyset pagination here (unlike sesooot) -- the search API is
    page-number based, so we just page until an empty `properties` list
    comes back.
    """
    import time

    for deal_type in deal_types:
        for ptype in property_types:
            page = 1
            while page <= max_pages_per_combo:
                payload = fetch_search_page(
                    page=page, city_id=city_id, deal_type=deal_type,
                    types=(ptype,), timeout=timeout,
                )
                items = payload.get("properties") or []
                if not items:
                    break
                for raw in items:
                    yield parse_item(raw)
                page += 1
                time.sleep(request_delay)


def build_detail_url_guess(detail: AdDetail) -> str:
    """CONFIRMED (2026-12-25, real curl): GET /s/<short_link> 301-redirects
    to the full canonical ad URL. Used for listing-card items, which don't
    have their own detail page fetched (so no canonical URL available
    directly). This is a redirect, not the final URL -- callers that need
    the final address (not just a working link) should follow it once."""
    if not detail.short_link:
        # No confirmed fallback for this case yet; callers should treat a
        # missing short_link as "no reliable URL available".
        return f"{BASE_URL}/s/"  # intentionally incomplete -- will 301 home
    return f"{BASE_URL}/s/{detail.short_link}"
