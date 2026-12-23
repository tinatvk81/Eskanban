"""HTTP client and HTML parsers for sesooot.ir (source key: "sesooot").

Site layout (discovered 2026-12-22, robots.txt does not disallow these paths):

- Category page:            GET /category/املاک
- Sub-category listing:     GET /sub-category/املاک/<sub-slug>          (dash form)
- City listing:             GET /s/<city-slug>                          (e.g. /s/مشهد)
- City tag listing:         GET /tag-city-ads/<province>-<city>         (e.g. خراسان-رضوي-مشهد)
- Ad detail page:           GET /ads/<code>/<slug>                      (code = 5-char id)
- Keyset pagination:        POST /ajax-load                             (city & tag pages)
                            POST /ajax-load-subcategory/<sub w/ spaces> (dash -> space)
                            POST /ajax-load-tag/<province-city>
                            form fields: limit, last_seen_created_at, last_seen_id
- Text search:              GET /search/<query>

Notes:
- There is NO server-side combination of city + sub-category; the connector must
  paginate a sub-category (nation-wide) and filter listings client-side on the
  "province , locality" span, or paginate /s/<city> (all categories mixed).
- The site has no neighbourhood model: listings show province + city/محله only
  ("همه محله ها" = province-wide). Mashhad has no per-neighbourhood slugs.
- Prices on listing cards are unreliable (e.g. rent cards show the deposit);
  always parse the real amounts from the ad detail page.
"""

from __future__ import annotations

import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Iterator

BASE_URL = "https://sesooot.ir"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

REAL_ESTATE_CATEGORY = "املاک"

# Locality slugs used by this connector.
CITY_SLUG_MASHHAD = "مشهد"
PROVINCE_FA_MASHHAD = "خراسان رضوي"  # note: site uses Arabic ي in province names

# Deal types emitted by the connector (aligned with common listing pipelines).
DEAL_SALE = "sale"                      # فروش
DEAL_RENT = "rent"                      # رهن و اجاره
DEAL_DEPOSIT_ONLY = "deposit_only"      # رهن (اجاره ماهانه صفر)
DEAL_SHORT_TERM_RENT = "short_term_rent"  # اجاره کوتاه‌مدت
DEAL_PRESALE = "presale"                # پروژه‌های ساخت و ساز / پیش‌خرید


@dataclass(frozen=True)
class Subcategory:
    """One املاک sub-category and how it maps onto deal/property types."""

    slug: str          # URL slug as used under /sub-category/املاک/...
    label_fa: str
    deal_type: str
    property_type: str


SUBCATEGORIES: tuple[Subcategory, ...] = (
    Subcategory("فروش-مسکونی", "فروش مسکونی", DEAL_SALE, "residential"),
    Subcategory("فروش-اداری-و-تجاری", "فروش اداری و تجاری", DEAL_SALE, "commercial"),
    Subcategory("اجاره-مسکونی", "اجاره مسکونی", DEAL_RENT, "residential"),
    Subcategory("اجاره-اداری-و-تجاری", "اجاره اداری و تجاری", DEAL_RENT, "commercial"),
    Subcategory("اجاره-کوتاه-مدت", "اجاره کوتاه‌مدت", DEAL_SHORT_TERM_RENT, "residential"),
    Subcategory("پروژههای-ساخت-و-ساز", "پروژه‌های ساخت و ساز", DEAL_PRESALE, "residential"),
)

# The AJAX pagination payload of a sub-category endpoint uses the slug with
# dashes replaced by spaces (e.g. "فروش مسکونی"), URL-encoded.


# --------------------------------------------------------------------------
# Low-level HTTP (stdlib only; swap for httpx/requests inside the project)
# --------------------------------------------------------------------------


def _request(url: str, data: dict[str, str] | None = None, timeout: float = 20.0) -> str:
    """GET (data=None) or POST form-encoded, returning the decoded body."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "fa,en;q=0.8",
        "X-Requested-With": "XMLHttpRequest",
    }
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _space_slug(slug: str) -> str:
    """AJAX sub-category endpoints take the slug with dashes as spaces."""
    return urllib.parse.quote(slug.replace("-", " "))


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------

_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def strip_tags(fragment: str) -> str:
    return _clean(re.sub(r"<[^>]+>", " ", fragment))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def to_int(text: str | None) -> int | None:
    """'200,000,000' / '۶۰' -> int; 'تماس بگیرید' / '' -> None."""
    if not text:
        return None
    digits = re.sub(r"[^\d]", "", text.translate(_PERSIAN_DIGITS))
    return int(digits) if digits else None


# --------------------------------------------------------------------------
# Listing-card parsing (shared by category page and AJAX payloads)
# --------------------------------------------------------------------------


@dataclass
class ListingCard:
    """One ad card from a listing page (list-level fields only)."""

    source_id: str | None        # numeric id, e.g. 53291
    created_at: str | None       # "2026-12-22 18:29:02" (absent on tag pages)
    code: str                    # short code in the ad URL, e.g. NHa7n
    slug: str                    # URL slug (title)
    url: str
    title: str
    province: str                # e.g. خراسان رضوي
    locality: str                # city / محله text, e.g. مشهد / همه محله ها
    price_text: str              # raw "قیمت : ..." text (unreliable for rents)
    thumb_url: str | None
    image_count: int | None


_ADS_ITEM_SPLIT = re.compile(r'(?=<div[^>]*class="ads ads-index)')
_ADS_URL_RE = re.compile(r'href="(https://sesooot\.ir/ads/([^/"]+)/([^"]*))"')


def _parse_card(segment: str) -> ListingCard | None:
    m = _ADS_URL_RE.search(segment)
    if not m:
        return None
    url, code, slug = m.group(1), m.group(2), m.group(3)

    title_m = re.search(r"<h3[^>]*>(.*?)</h3>", segment, re.S)
    loc_m = re.search(r'ads-sub-info[^>]*>\s*<span>([^<]+)</span>', segment)
    price_m = re.search(r'price-ads-box[^>]*>.*?<small>(.*?)</small>', segment, re.S)
    thumb_m = re.search(r'<img[^>]*src="([^"]+)"', segment)
    count_m = re.search(r'imgCount[^>]*>\s*<small>(\d+)</small>', segment)

    province, locality = "", ""
    if loc_m:
        parts = loc_m.group(1).split(",")
        province = parts[0].strip() if parts else ""
        locality = parts[1].strip() if len(parts) > 1 else ""

    return ListingCard(
        source_id=re.search(r'data-id="(\d+)"', segment).group(1)
        if re.search(r'data-id="(\d+)"', segment) else None,
        created_at=(re.search(r'data-created-at="([^"]+)"', segment) or [None, None])[1],
        code=code,
        slug=slug,
        url=url,
        title=strip_tags(title_m.group(1)) if title_m else "",
        province=province,
        locality=locality,
        price_text=strip_tags(price_m.group(1)) if price_m else "",
        thumb_url=thumb_m.group(1) if thumb_m else None,
        image_count=int(count_m.group(1)) if count_m else None,
    )


def parse_listing_cards(html: str) -> list[ListingCard]:
    """Extract every ad card from any listing page / AJAX payload."""
    cards: list[ListingCard] = []
    seen: set[str] = set()
    for segment in _ADS_ITEM_SPLIT.split(html):
        if "/ads/" not in segment:
            continue
        card = _parse_card(segment)
        if card and card.code not in seen:
            seen.add(card.code)
            cards.append(card)
    return cards


# --------------------------------------------------------------------------
# Keyset-paginated iterators
# --------------------------------------------------------------------------


def _paginate(
    first_url: str,
    ajax_url: str,
    page_limit: int,
    max_items: int | None,
    request_delay: float,
    timeout: float,
) -> Iterator[ListingCard]:
    """Yield cards from the first page, then POST keyset pages until exhausted."""
    html = _request(first_url, timeout=timeout)
    cards = parse_listing_cards(html)
    if not cards:
        return
    emitted = 0
    for card in cards:
        yield card
        emitted += 1
        if max_items is not None and emitted >= max_items:
            return

    last = cards[-1]
    while last.source_id and last.created_at:
        time.sleep(request_delay)
        payload = _request(
            ajax_url,
            data={
                "limit": str(page_limit),
                "last_seen_created_at": last.created_at,
                "last_seen_id": last.source_id,
            },
            timeout=timeout,
        )
        cards = parse_listing_cards(payload)
        if not cards:
            return
        for card in cards:
            yield card
            emitted += 1
            if max_items is not None and emitted >= max_items:
                return
        last = cards[-1]


def iter_subcategory_cards(
    subcat_slug: str,
    page_limit: int = 18,
    max_items: int | None = None,
    request_delay: float = 0.8,
    timeout: float = 20.0,
) -> Iterator[ListingCard]:
    """All ads of one املاک sub-category, newest first (nation-wide)."""
    yield from _paginate(
        first_url=f"{BASE_URL}/sub-category/{urllib.parse.quote(REAL_ESTATE_CATEGORY)}/{urllib.parse.quote(subcat_slug)}",
        ajax_url=f"{BASE_URL}/ajax-load-subcategory/{_space_slug(subcat_slug)}",
        page_limit=page_limit,
        max_items=max_items,
        request_delay=request_delay,
        timeout=timeout,
    )


def iter_city_cards(
    city_slug: str,
    page_limit: int = 18,
    max_items: int | None = None,
    request_delay: float = 0.8,
    timeout: float = 20.0,
) -> Iterator[ListingCard]:
    """All ads of one city across every category (not filtered by category)."""
    yield from _paginate(
        first_url=f"{BASE_URL}/s/{urllib.parse.quote(city_slug)}",
        ajax_url=f"{BASE_URL}/ajax-load",
        page_limit=page_limit,
        max_items=max_items,
        request_delay=request_delay,
        timeout=timeout,
    )


def iter_city_tag_cards(
    province_fa: str,
    city_fa: str,
    page_limit: int = 18,
    max_items: int | None = None,
    request_delay: float = 0.8,
    timeout: float = 20.0,
) -> Iterator[ListingCard]:
    """Ads tagged with the city, e.g. iter_city_tag_cards('خراسان رضوي', 'مشهد')."""
    tag = urllib.parse.quote(f"{province_fa}-{city_fa}".replace(" ", "-"))
    yield from _paginate(
        first_url=f"{BASE_URL}/tag-city-ads/{tag}",
        ajax_url=f"{BASE_URL}/ajax-load-tag/{tag}",
        page_limit=page_limit,
        max_items=max_items,
        request_delay=request_delay,
        timeout=timeout,
    )


# --------------------------------------------------------------------------
# Ad detail page
# --------------------------------------------------------------------------


@dataclass
class AdDetail:
    code: str
    url: str
    title: str
    subcategory_slug: str | None
    subcategory_label: str | None
    deal_type: str | None
    property_type: str | None
    province: str
    locality: str                 # text after "محله" on the detail page
    tier: str | None              # ویترین / ویژه / سراسری
    price_toman: int | None
    deposit_toman: int | None     # ودیعه
    monthly_rent_toman: int | None
    rent_convertible: str | None  # ودیعه و اجاره (تبدیل status)
    build_year: int | None
    area_m2: int | None
    rooms: int | None
    floor: int | None
    has_elevator: bool | None
    has_parking: bool | None
    has_storage: bool | None
    address: str | None
    description: str | None
    phone: str | None
    advertiser: str | None        # شخصی / مشاور املاک
    images: list[str] = field(default_factory=list)
    raw_fields: dict[str, str] = field(default_factory=dict)


_SUBINFO_ROW_RE = re.compile(
    r'<div class="sub-infos[^"]*"[^>]*>\s*<span[^>]*>(.*?)</span>\s*<span[^>]*>(.*?)</span>',
    re.S,
)

_BOOL_LABELS = {
    "آسانسور": "has_elevator",
    "پارکینگ": "has_parking",
    "انباری": "has_storage",
    "انبار": "has_storage",
}

_BOOL_YES = {"دارد", "yes", "بله"}


def _to_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return _clean(value) in _BOOL_YES


def _valid_build_year(value: int | None) -> int | None:
    """sesooot occasionally shows a malformed/truncated build year on the
    source page itself (observed: "۴۰۵" instead of a 4-digit Jalali year).
    Anything outside the plausible Jalali range is dropped rather than
    stored, so one bad field doesn't block the rest of the listing (the
    downstream vocab validation rejects years outside 1200-1600 and fails
    the whole record otherwise).
    """
    if value is None or not (1200 <= value <= 1600):
        return None
    return value


def _valid_bounded_int(value: int | None, minimum: int, maximum: int) -> int | None:
    """Same rationale as _valid_build_year: sesooot's raw fields occasionally
    carry a malformed/concatenated number. Anything outside the range the
    downstream mapper itself enforces is dropped here instead of being
    stored, so one bad field doesn't fail the whole record.
    """
    if value is None or not (minimum <= value <= maximum):
        return None
    return value

def _parse_deal_type(subcat_slug: str | None, fields: dict[str, str]) -> str | None:
    for sub in SUBCATEGORIES:
        if sub.slug == subcat_slug:
            if sub.deal_type == DEAL_RENT:
                rent = to_int(fields.get("اجاره ماهانه"))
                return DEAL_DEPOSIT_ONLY if rent == 0 else DEAL_RENT
            return sub.deal_type
    return None


def _parse_property_type(subcat_slug: str | None) -> str | None:
    for sub in SUBCATEGORIES:
        if sub.slug == subcat_slug:
            return sub.property_type
    return None


def fetch_ad_detail(code: str, slug: str | None = None, timeout: float = 20.0) -> AdDetail:
    """Fetch and parse one ad page.

    `code` is the 5-char id in /ads/<code>/<slug>; the slug part is REQUIRED
    by the site (a slug-less URL 302s to the homepage), so pass the slug from
    the listing card when available.
    """
    if slug:
        url = f"{BASE_URL}/ads/{urllib.parse.quote(code)}/{urllib.parse.quote(slug)}"
    else:
        url = f"{BASE_URL}/ads/{urllib.parse.quote(code)}/"
    html = _request(url, timeout=timeout)
    # Detail-only markers; the homepage (slug-less 302 target) has neither.
    if "ads-desc" not in html and "ads-info-box-3" not in html:
        raise ValueError(
            f"ad {code} returned no detail page (bad code or missing slug): {url!r}"
        )

    m = re.search(
        r'href="' + re.escape(BASE_URL) + r'/sub-category/([^/]+)/([^"]+)"', html
    )
    subcat_slug = m.group(2) if m else None

    # Location line: "استان , محله X"
    loc_m = re.search(r'ads-info-box-3.*?<p>\s*([^<]+?)\s*</p>', html, re.S)
    province, locality = "", ""
    if loc_m:
        text = strip_tags(loc_m.group(1))
        text = re.sub(r"^محله\s*", "", text)
        parts = text.split(",")
        province = parts[0].strip() if parts else ""
        if len(parts) > 1:
            locality = re.sub(r"^محله\s*", "", parts[1].strip())

    tier_m = re.search(r"optins-info[^>]*>\s*([^<]+?)\s*<", html)

    fields: dict[str, str] = {}
    for label_frag, value_frag in _SUBINFO_ROW_RE.findall(html):
        label = strip_tags(label_frag)
        value = strip_tags(value_frag)
        if label and label not in fields:
            fields[label] = value

    addr_m = re.search(r"آدرس : </span><br><span>(.*?)</span>", html, re.S)
    desc_m = re.search(r'<div class=ads-desc>(.*?)</div>', html, re.S)
    phone_m = re.search(r'href="tel:([\d+]+)"', html)
    adv_m = re.search(r"آگهی دهنده\s*</span>\s*<span[^>]*>([^<]+)</span>", html)

    images = sorted(
        set(re.findall(r'https://sesooot\.ir/public/img/\d{4}/[^"\']+', html))
    )

    return AdDetail(
        code=code,
        url=url,
        title=strip_tags(re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1))
        if re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S) else "",
        subcategory_slug=subcat_slug,
        subcategory_label=next(
            (s.label_fa for s in SUBCATEGORIES if s.slug == subcat_slug), subcat_slug
        ),
        deal_type=_parse_deal_type(subcat_slug, fields),
        property_type=_parse_property_type(subcat_slug),
        province=province,
        locality=locality,
        tier=strip_tags(tier_m.group(1)) if tier_m else None,
        price_toman=to_int(fields.get("قیمت")),
        deposit_toman=to_int(fields.get("ودیعه")),
        monthly_rent_toman=to_int(fields.get("اجاره ماهانه")),
        rent_convertible=fields.get("ودیعه و اجاره"),
        build_year=_valid_build_year(to_int(fields.get("سال ساخت"))),
        area_m2=_valid_bounded_int(to_int(fields.get("متراژ")), 0, 1_000_000),
        rooms=_valid_bounded_int(to_int(fields.get("تعداد اتاق")), 0, 100),
        floor=_valid_bounded_int(to_int(fields.get("طبقه")), -10, 200),
        has_elevator=_to_bool(fields.get("آسانسور")),
        has_parking=_to_bool(fields.get("پارکینگ")),
        has_storage=_to_bool(fields.get("انباری") or fields.get("انبار")),
        address=strip_tags(addr_m.group(1)) if addr_m else None,
        description=strip_tags(desc_m.group(1)) if desc_m else None,
        phone=phone_m.group(1) if phone_m else None,
        advertiser=strip_tags(adv_m.group(1)) if adv_m else None,
        images=images,
        raw_fields=fields,
    )


# --------------------------------------------------------------------------
# Province -> locality index (from the "انتخاب شهر" modal on any page)
# --------------------------------------------------------------------------


def parse_locality_index(html: str) -> dict[str, list[dict[str, str]]]:
    """Return {'خراسان رضوي': [{'slug': ..., 'name': ...}, ...], ...}.

    Parses the state accordion: each 'همه محله های <province>' header starts a
    city-box that contains every locality slug of that province (cities only —
    the site has no neighbourhood level for Mashhad).
    """
    index: dict[str, list[dict[str, str]]] = {}
    markers = list(
        re.finditer(r'همه محله های ([^<]+)</a>', html)
    )
    for i, marker in enumerate(markers):
        province = _clean(marker.group(1))
        start = marker.end()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(html)
        segment = html[start:end]
        entries = re.findall(
            r'url="https://sesooot\.ir/s/([^"]+)"[^>]*>'
            r'<a class="city-item[^"]*">\s*([^<]+?)\s*</a>',
            segment,
        )
        index[province] = [{"slug": s, "name": _clean(n)} for s, n in entries]
    return index


def fetch_locality_index(timeout: float = 20.0) -> dict[str, list[dict[str, str]]]:
    """Download any listing page and extract the full province/locality index."""
    html = _request(
        f"{BASE_URL}/sub-category/{urllib.parse.quote(REAL_ESTATE_CATEGORY)}/"
        f"{urllib.parse.quote(SUBCATEGORIES[0].slug)}",
        timeout=timeout,
    )
    return parse_locality_index(html)

