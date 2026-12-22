"""ListingConnector implementation for the "sesooot" source (contracts F7).

Implements app.ingest.contracts.ListingConnector exactly:

    source_key -> "sesooot"
    fetch_listings() -> Iterable[RawListing | OutOfScopeListing]

Each yielded RawListing is a Mapping whose keys mirror the NormalizedListing
fields, so mapper.py can build a NormalizedListing directly; unknown-domain
values are documented below under "Field mapping assumptions".

Integration points (apps/api):
1. app/domain/sources.py — append one SourceInfo row (status PLANNED until the
   access gate is recorded in docs/listing-sources.md, then ENABLED):
       SourceInfo("sesooot", "سه‌سوت", "Sesooot", SourceStatus.PLANNED,
                  ("sesooot.ir", "www.sesooot.ir"))
2. app/ingest/registry.py — CONNECTORS["sesooot"] = SesootConnector
   (the factory is Callable[[], ListingConnector]; all constructor args default
   to the Mashhad scope chosen for this phase).
3. docs/listing-sources.md — mirror the same row.

Access gate evidence (2026-12-22):
- robots.txt forbids only /activities/, /database/, /lib/, /public/,
  /template/admin/, /template/auth/ and /index.php — listing pages, /s/...,
  /tag-city-ads/... and the POST /ajax-load* pagination endpoints are allowed.
- No login / CAPTCHA / API key for read paths; owner phone is embedded in the
  detail page HTML (href="tel:...").
- Politeness: sequential requests, keyset pagination, delay between pages and
  between detail fetches; no concurrency.

Field mapping assumptions (rename in ONE place here if mapper.py disagrees):
- deal_type: "sale" / "rent". Deposit-only ads (رهن) stay deal_type="rent"
  with monthly_rent=0 (an explicitly observed zero, per the observed_fields
  contract) and a price_note. اجاره-کوتاه-مدت keeps deal_type="rent"; the
  sesooot sub-category is preserved in the "sesooot_subcategory" extra key.
- property_types: ("residential",) or ("commercial",) from the sub-category.
- amenities tokens: "elevator" / "parking" / "storage" (only when present).
- The site has no neighbourhood level; district stays None and the free-text
  locality/address is carried in location_raw / address (neighbourhood
  extraction belongs to mapper.py).
- NormalizedListing has no description field; sesooot's توضیحات is passed
  through under the extra key "sesooot_description" so nothing is dropped.
- price rows "تماس بگیرید" are observed-empty: price_total=None but the field
  is listed in observed_fields and price_note carries the raw text.
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from datetime import date, datetime

from app.ingest.contracts import FieldEvidence, OutOfScopeListing, RawListing
from app.ingest.sesooot import (
    AdDetail,
    CITY_SLUG_MASHHAD,
    DEAL_DEPOSIT_ONLY,
    DEAL_PRESALE,
    DEAL_RENT,
    DEAL_SALE,
    DEAL_SHORT_TERM_RENT,
    PROVINCE_FA_MASHHAD,
    SUBCATEGORIES,
    ListingCard,
    fetch_ad_detail,
    iter_subcategory_cards,
)

# The listing span shows "province , locality". Ads where the seller picked the
# whole province show "همه محله ها"; include them behind a flag because they
# may belong to any city of the province (not only Mashhad).
PROVINCE_WIDE_LOCALITY = "همه محله ها"

_AD_URL_RE = re.compile(r"/ads/([^/]+)(?:/([^/?#]+))?")
_SELLER_PRIVATE = "شخصی"
_SELLER_AGENCY = "مشاور"

# (AdDetail attr, amenity token, page label for evidence)
_AMENITY_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("has_elevator", "elevator", "آسانسور"),
    ("has_parking", "parking", "پارکینگ"),
    ("has_storage", "storage", "انباری"),
)




# ---- Mashhad neighbourhood lexicon: district mined from address/title ----
# sesooot.ir has no neighbourhood model; free text is mapped onto a canonical
# district. Longest-then-earliest match wins; word-boundary guards stop
# substrings like "گلهای وکیل‌آباد" from matching "گلها".
MASHHAD_DISTRICT_NAMES: tuple[tuple[str, str], ...] = (
    ("وکیل‌آباد", "وکیل‌آباد"), ("سجاد", "سجاد"), ("احمدآباد", "احمدآباد"),
    ("نقویه", "نقویه"), ("امیرآباد", "امیرآباد"), ("هاشمی‌نژاد", "هاشمی‌نژاد"),
    ("کوهسنگی", "کوهسنگی"), ("کوه سنگی", "کوهسنگی"),
    ("طوس", "طوس"), ("خیام", "خیام"), ("فوکا", "فوکا"), ("افق", "افق"),
    ("ده‌نو", "ده‌نو"), ("دهنو", "ده‌نو"),
    ("عباس‌آباد", "عباس‌آباد"), ("راستی", "راستی"),
    ("شهید کاوه", "شهید کاوه"), ("کاوه", "شهید کاوه"),
    ("ابوذر", "ابوذر"), ("آزادشهر", "آزادشهر"), ("گلشهر", "گلشهر"),
    ("شهرک ولی‌عصر", "شهرک ولی‌عصر"), ("ولی‌عصر", "شهرک ولی‌عصر"),
    ("فردوسی", "فردوسی"), ("دلاویز", "دلاویز"), ("اسکناس", "اسکناس"),
    ("برغمد", "برغمد"), ("ملک‌آباد", "ملک‌آباد"), ("سعدی", "سعدی"),
    ("مصفا", "مصفا"), ("میثاق", "میثاق"), ("شهرک لادن", "شهرک لادن"),
)


def _district_regex(name):
    sep = r"[\u200c\s]{0,2}"
    if name.endswith("آباد") and len(name) > 4:
        body = sep.join((re.escape(name[:-4].replace("\u200c", "")), re.escape("آباد")))
    else:
        body = sep.join(re.escape(part) for part in re.split(r"[\u200c\s]+", name))
    return re.compile(r"(?<![A-Za-z0-9۰-۹آ-ی])" + body + r"(?![A-Za-z0-9۰-۹آ-ی])")


_DISTRICT_RES = tuple(
    (_district_regex(pattern), display) for pattern, display in MASHHAD_DISTRICT_NAMES
)


def _extract_district(*texts):
    text = " ".join(t for t in texts if t)
    if not text:
        return None
    text = text.replace("ي", "ی").replace("ك", "ک").replace("أ", "ا").replace("إ", "ا")
    best_key = None
    best_display = None
    for rx, display in _DISTRICT_RES:
        m = rx.search(text)
        if m is None:
            continue
        key = (m.start(), -(m.end() - m.start()))
        if best_key is None or key < best_key:
            best_key = key
            best_display = display
    return best_display

class SesootConnector:
    """Sesooot real-estate connector, city-scoped (default: Mashhad)."""

    def __init__(
        self,
        city_slug: str = CITY_SLUG_MASHHAD,
        province_fa: str = PROVINCE_FA_MASHHAD,
        include_province_wide: bool = True,
        request_delay: float = 0.8,
        timeout: float = 20.0,
    ) -> None:
        self.city_slug = city_slug
        self.province_fa = province_fa
        self.include_province_wide = include_province_wide
        self.request_delay = request_delay
        self.timeout = timeout

    # ------------------------------------------------------------------
    # ListingConnector protocol
    # ------------------------------------------------------------------

    @property
    def source_key(self) -> str:
        return "sesooot"

    def fetch_listings(self) -> Iterable[RawListing | OutOfScopeListing]:
        """In-scope listings for the configured city (default Mashhad).

        The site has no combined city+sub-category URL, so we paginate each of
        the six املاک sub-categories (nation-wide, newest first) and keep cards
        whose span matches the city. Cards outside the scope are positively
        identified but are NOT yielded as OutOfScopeListing here: the bulk
        scan sees thousands per cycle and OutOfScopeListing is meant for
        positively targeted records (see fetch_by_url). Detail pages are
        fetched per in-scope card because list-card prices are unreliable
        (rent cards show the deposit under "قیمت").
        """
        seen: set[str] = set()
        for sub in SUBCATEGORIES:
            for card in iter_subcategory_cards(
                sub.slug,
                max_items=300,
                request_delay=self.request_delay,
                timeout=self.timeout,
            ):
                if card.code in seen or not self._card_matches_city(card):
                    continue
                seen.add(card.code)
                time.sleep(self.request_delay)
                try:
                    detail = fetch_ad_detail(
                        card.code, slug=card.slug, timeout=self.timeout
                    )
                except ValueError:
                    # Detail page missing (deleted mid-scan / slug changed):
                    # nothing to record, retry on a later cycle.
                    continue
                yield self._to_raw_listing(card, detail)

    # ------------------------------------------------------------------
    # Targeted fetch (pasted-URL ingestion path)
    # ------------------------------------------------------------------

    def fetch_by_url(self, url: str) -> RawListing | OutOfScopeListing:
        """One ad identified from a pasted sesooot URL.

        Mirrors the OutOfScopeListing contract: a positively identified ad
        that lies outside the ingestion scope is returned with a reason
        instead of being dropped silently.
        """
        m = _AD_URL_RE.search(url)
        if not m:
            return OutOfScopeListing(
                source=self.source_key,
                external_id=url,
                url=url,
                reason="unresolvable_url: not a sesooot /ads/<code>/<slug> URL",
            )
        code, slug = m.group(1), m.group(2)
        if not slug:
            # The site 302s slug-less URLs to the homepage.
            return OutOfScopeListing(
                source=self.source_key,
                external_id=code,
                url=url,
                reason="unresolvable_url: sesooot ad URLs require the slug part",
            )
        try:
            detail = fetch_ad_detail(code, slug=slug, timeout=self.timeout)
        except ValueError:
            return OutOfScopeListing(
                source=self.source_key,
                external_id=code,
                url=url,
                reason="unresolvable_url: detail page not served (removed or typo)",
            )
        if detail.province != self.province_fa or (
            not self._locality_matches(detail.locality)
        ):
            return OutOfScopeListing(
                source=self.source_key,
                external_id=code,
                url=url,
                reason=f"outside_scope_city: {detail.province} , {detail.locality}",
            )
        return self._to_raw_listing(None, detail)

    # ------------------------------------------------------------------
    # Scope filtering
    # ------------------------------------------------------------------

    def _card_matches_city(self, card: ListingCard) -> bool:
        return card.province == self.province_fa and self._locality_matches(
            card.locality
        )

    def _locality_matches(self, locality: str) -> bool:
        if locality == self.city_slug:
            return True
        return self.include_province_wide and locality == PROVINCE_WIDE_LOCALITY

    # ------------------------------------------------------------------
    # RawListing construction
    # ------------------------------------------------------------------

    def _to_raw_listing(
        self, card: ListingCard | None, detail: AdDetail
    ) -> dict[str, object]:
        evidence: list[FieldEvidence] = []

        def ev(field_name: str, value: object, section: str, method: str) -> None:
            evidence.append(
                FieldEvidence(
                    field_name=field_name,
                    value=value,
                    source_section=section,
                    extraction_method=method,
                )
            )

        seller_type = self._seller_type(detail.advertiser)
        if detail.advertiser:
            ev("seller_type", detail.advertiser, "آگهی دهنده", "html_regex")

        amenities: list[str] = []
        for attr, token, label in _AMENITY_FIELDS:
            value = getattr(detail, attr)
            if value is not None:
                ev("amenities", (token, value), label, "html_regex")
                if value:
                    amenities.append(token)

        price_note_parts: list[str] = []
        if detail.raw_fields.get("قیمت") and detail.price_toman is None:
            price_note_parts.append(f"قیمت: {detail.raw_fields['قیمت']}")
        if detail.rent_convertible:
            price_note_parts.append(f"ودیعه و اجاره: {detail.rent_convertible}")

        deal_type = self._deal_type(detail)
        if detail.deal_type == DEAL_DEPOSIT_ONLY:
            price_note_parts.append("رهن تنها (اجاره ماهانه ۰)")

        price_total = detail.price_toman
        if price_total is not None:
            ev("price_total", price_total, "sub-infos: قیمت", "html_regex")
        if detail.deposit_toman is not None:
            ev("deposit", detail.deposit_toman, "sub-infos: ودیعه", "html_regex")
        monthly_rent = detail.monthly_rent_toman
        if monthly_rent is not None:
            ev("monthly_rent", monthly_rent, "sub-infos: اجاره ماهانه", "html_regex")

        price_per_m2 = (
            price_total // detail.area_m2
            if price_total is not None and detail.area_m2
            else None
        )

        # city_name: the detail locality is city-level ("محله مشهد" → مشهد);
        # province-wide ads have no certain city, so it stays None.
        locality = detail.locality or None
        city_name = None
        if locality and locality != PROVINCE_WIDE_LOCALITY:
            city_name = locality

        posted_at: date | None = None
        if card and card.created_at:
            try:
                posted_at = datetime.strptime(
                    card.created_at, "%Y-%m-%d %H:%M:%S"
                ).date()
                ev("posted_at", card.created_at, "listing card data-created-at",
                   "keyset_card")
            except ValueError:
                posted_at = None

        observed: set[str] = set(e.field_name for e in evidence)
        for field_name, value in (
            ("title", detail.title or None),
            ("owner_phone", detail.phone),
            ("province_name", detail.province or None),
            ("city_name", city_name),
            ("address", detail.address),
            ("deal_type", deal_type),
            ("built_area_m2", detail.area_m2),
            ("rooms", detail.rooms),
            ("floor", detail.floor),
            ("build_year", detail.build_year),
            ("price_total", price_total),
            ("price_per_m2", price_per_m2),
            ("deposit", detail.deposit_toman),
            ("monthly_rent", monthly_rent),
            ("posted_at", posted_at),
        ):
            if value is not None:
                observed.add(field_name)

        if detail.title:
            ev("title", detail.title, "h1", "html_regex")
        if detail.phone:
            ev("owner_phone", detail.phone, "tel: href", "html_regex")
        if detail.area_m2 is not None:
            ev("built_area_m2", detail.area_m2, "sub-infos: متراژ", "html_regex")
        if detail.rooms is not None:
            ev("rooms", detail.rooms, "sub-infos: تعداد اتاق", "html_regex")
        if detail.floor is not None:
            ev("floor", detail.floor, "sub-infos: طبقه", "html_regex")
        if detail.build_year is not None:
            ev("build_year", detail.build_year, "sub-infos: سال ساخت", "html_regex")
        district = _extract_district(detail.address, detail.title)
        if detail.address:
            ev("address", detail.address, "آدرس", "html_regex")
            if district:
                ev("district", district, "آدرس/عنوان", "lexicon")

        return {
            # NormalizedListing-shaped keys
            "source": self.source_key,
            "external_id": detail.code,
            "url": detail.url,
            "title": detail.title or None,
            "owner_name": None,
            "owner_phone": detail.phone,
            "seller_type": seller_type,
            "province_name": detail.province or None,
            "city_name": city_name,
            "location_raw": f"{detail.province} , محله {detail.locality}".strip(),
            "address": detail.address,
            "location_url": None,
            "city_id": None,
            "district": district,
            "deal_type": deal_type,
            "property_types": self._property_types(detail),
            "land_area_m2": None,
            "built_area_m2": detail.area_m2,
            "rooms": detail.rooms,
            "floor": detail.floor,
            "total_floors": None,
            "total_units": None,
            "build_year": detail.build_year,
            "direction": None,
            "is_corner": None,
            "amenities": tuple(amenities),
            "custom_amenities": (),
            "document_type": None,
            "document_note": None,
            "ownership_dang": None,
            "is_divided": None,
            "deed_scope": None,
            "ownership_kind": None,
            "occupancy": None,
            "vacate_date": None,
            "price_total": price_total,
            "price_per_m2": price_per_m2,
            "deposit": detail.deposit_toman,
            "monthly_rent": monthly_rent,
            "convertible_options": (),
            "price_status": None,
            "price_note": " | ".join(price_note_parts) or None,
            "contract_end_date": None,
            "delivery_date": None,
            "payment_terms": None,
            "posted_at": posted_at,
            "observed_fields": frozenset(observed),
            "field_evidence": tuple(evidence),
            # Source-specific extras (mapper.py may ignore or lift later)
            "sesooot_subcategory": detail.subcategory_label,
            "sesooot_tier": detail.tier,
            "sesooot_locality": detail.locality or None,
            "sesooot_images": tuple(detail.images),
            "sesooot_description": detail.description,
            "sesooot_advertiser_raw": detail.advertiser,
            "sesooot_numeric_id": (
                str(card.source_id) if card and card.source_id else None
            ),
            "sesooot_first_seen_created_at": (
                card.created_at if card else None
            ),
        }

    # ------------------------------------------------------------------
    # Small mappers
    # ------------------------------------------------------------------

    def _deal_type(self, detail: AdDetail) -> str:
        if detail.deal_type in (DEAL_SALE, DEAL_PRESALE):
            return "sale"
        if detail.deal_type in (
            DEAL_RENT, DEAL_DEPOSIT_ONLY, DEAL_SHORT_TERM_RENT
        ):
            return "rent"
        return "sale" if "فروش" in (detail.subcategory_label or "") else "rent"

    def _property_types(self, detail: AdDetail) -> tuple[str, ...]:
        if detail.property_type == "commercial":
            return ("commercial",)
        return ("residential",)

    def _seller_type(self, advertiser: str | None) -> str | None:
        if not advertiser:
            return None
        if _SELLER_PRIVATE in advertiser:
            return "private_person"
        if _SELLER_AGENCY in advertiser:
            return "agency"
        return "unknown"

