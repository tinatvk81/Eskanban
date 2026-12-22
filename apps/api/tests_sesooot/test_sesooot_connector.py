"""Contract tests for SesootConnector (run inside the repo, e.g. apps/api).

Usage:
    pytest tests/test_sesooot_connector.py -v
    SESOOOT_LIVE=1 pytest tests/test_sesooot_connector.py -v -k live   # live network smoke

Fixtures are saved real sesooot pages (tests/fixtures/), so no network is
needed for the offline tests.
"""

from __future__ import annotations

import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

# Make `app` importable whether pytest is run from apps/api, repo root, etc.
try:
    import app.ingest.sesooot  # noqa: F401
except ImportError:  # pragma: no cover
    _here = Path(__file__).resolve().parent
    for _p in [_here, *_here.parents]:
        if (_p / "app" / "ingest" / "sesooot.py").exists():
            sys.path.insert(0, str(_p))
            break
    import app.ingest.sesooot  # noqa: F401

from app.ingest import sesooot as ses
from app.ingest.contracts import NormalizedListing, OutOfScopeListing
from app.ingest.sesooot import ListingCard
from app.ingest.sesooot_connector import SesootConnector

FIXTURES = Path(__file__).resolve().parent / "fixtures"
_FIXTURE_URLS = {
    "ad_rent.html": "https://sesooot.ir/ads/NHa7n/رهن-و-اجاره",
    "ad_sale.html": "https://sesooot.ir/ads/C3QmX/فروش-آپارتمان۱۸۰متری-امیرآباد",
}
_MIN_FIXTURE_BYTES = 50_000  # real ad pages are ~300KB; shells are tiny


def _ensure_fixture(name: str) -> Path | None:
    path = FIXTURES / name
    if path.exists() and path.stat().st_size >= _MIN_FIXTURE_BYTES:
        return path
    FIXTURES.mkdir(parents=True, exist_ok=True)
    try:
        # sesooot URLs contain Persian characters — percent-encode the path
        parts = urllib.parse.urlsplit(_FIXTURE_URLS[name])
        quoted = urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, urllib.parse.quote(parts.path),
             parts.query, parts.fragment)
        )
        req = urllib.request.Request(
            quoted, headers={"User-Agent": "Mozilla/5.0 (sesooot-ingest-test)"}
        )
        data = urllib.request.urlopen(req, timeout=30).read()
        if len(data) < _MIN_FIXTURE_BYTES:
            raise ValueError(f"page too small ({len(data)} bytes)")
        path.write_bytes(data)
        return path
    except Exception:
        return None


_rent_path = _ensure_fixture("ad_rent.html")
_sale_path = _ensure_fixture("ad_sale.html")
if _rent_path is None or _sale_path is None:
    import pytest

    pytest.skip(
        "sesooot fixtures unavailable (offline and fixtures/ missing or stale)",
        allow_module_level=True,
    )
RENT_HTML = _rent_path.read_text(encoding="utf-8")
SALE_HTML = _sale_path.read_text(encoding="utf-8")

NORMALIZED_KEYS = set(NormalizedListing.__dataclass_fields__)


def make_card(code="NHa7n", slug="رهن-و-اجاره", province="خراسان رضوي",
              locality="مشهد", cid="53291", created="2026-12-22 18:29:02"):
    return ListingCard(
        source_id=cid, created_at=created, code=code, slug=slug,
        url=f"https://sesooot.ir/ads/{code}/{slug}", title=slug.replace("-", " "),
        province=province, locality=locality,
        price_text="قیمت : تماس بگیرید", thumb_url=None, image_count=None,
    )


def patch_html(monkeypatch, rent=RENT_HTML, sale=SALE_HTML):
    """Route detail requests by code: NHa7n → rent fixture, C3QmX → sale fixture."""
    def fake_request(url, data=None, timeout=20.0):
        if "C3QmX" in url:
            return sale
        if "NHa7n" in url:
            return rent
        raise AssertionError(f"unexpected URL in test: {url}")
    monkeypatch.setattr(ses, "_request", fake_request)


# ---------------------------------------------------------------------------
# RawListing / NormalizedListing compatibility
# ---------------------------------------------------------------------------

def test_source_key_property():
    assert SesootConnector().source_key == "sesooot"


def test_raw_listing_covers_every_normalized_key(monkeypatch):
    patch_html(monkeypatch)
    c = SesootConnector(request_delay=0)
    raw = c._to_raw_listing(
        make_card(), ses.fetch_ad_detail("NHa7n", slug="رهن-و-اجاره")
    )
    missing = NORMALIZED_KEYS - set(raw)
    assert not missing, f"missing keys: {sorted(missing)}"
    # And it really constructs as a NormalizedListing:
    nl = NormalizedListing(**{k: v for k, v in raw.items() if k in NORMALIZED_KEYS})
    assert nl.source == "sesooot" and nl.external_id == "NHa7n"


def test_rent_mapping(monkeypatch):
    patch_html(monkeypatch)
    c = SesootConnector(request_delay=0)
    raw = c._to_raw_listing(
        make_card(), ses.fetch_ad_detail("NHa7n", slug="رهن-و-اجاره")
    )
    assert raw["deal_type"] == "rent"
    assert raw["deposit"] == 200_000_000 and raw["monthly_rent"] == 15_000_000
    assert raw["seller_type"] == "agency"
    assert raw["city_name"] == "مشهد" and raw["province_name"] == "خراسان رضوي"
    assert "elevator" in raw["amenities"] and "parking" not in raw["amenities"]
    assert raw["owner_phone"] == "09916535348"
    assert raw["posted_at"] is not None
    assert "رهن تنها" not in (raw["price_note"] or "")
    assert "monthly_rent" in raw["observed_fields"]
    assert len(raw["field_evidence"]) >= 5
    assert raw["sesooot_subcategory"] == "اجاره مسکونی"


def test_deposit_only_mapping(monkeypatch):
    rent_zero = RENT_HTML.replace("15,000,000", "0")
    monkeypatch.setattr(ses, "_request", lambda *a, **k: rent_zero)
    c = SesootConnector(request_delay=0)
    raw = c._to_raw_listing(None, ses.fetch_ad_detail("NHa7n", slug="رهن-و-اجاره"))
    assert raw["monthly_rent"] == 0 and raw["deal_type"] == "rent"
    assert "رهن تنها" in (raw["price_note"] or "")


def test_sale_mapping(monkeypatch):
    patch_html(monkeypatch)
    c = SesootConnector(request_delay=0)
    raw = c._to_raw_listing(
        None, ses.fetch_ad_detail("C3QmX", slug="فروش-آپارتمان۱۸۰متری-امیرآباد")
    )
    assert raw["deal_type"] == "sale"
    assert raw["price_total"] == 22_800_000_000
    assert raw["price_per_m2"] == 22_800_000_000 // 180
    assert raw["city_name"] == "بندرعباس"


# ---------------------------------------------------------------------------
# fetch_by_url
# ---------------------------------------------------------------------------

def test_fetch_by_url_in_scope(monkeypatch):
    patch_html(monkeypatch)
    raw = SesootConnector().fetch_by_url("https://sesooot.ir/ads/NHa7n/رهن-و-اجاره")
    assert isinstance(raw, dict) and raw["external_id"] == "NHa7n"


def test_fetch_by_url_out_of_scope(monkeypatch):
    patch_html(monkeypatch)
    res = SesootConnector().fetch_by_url(
        "https://sesooot.ir/ads/C3QmX/فروش-آپارتمان۱۸۰متری-امیرآباد"
    )
    assert isinstance(res, OutOfScopeListing)
    assert res.reason.startswith("outside_scope_city")


def test_fetch_by_url_slugless(monkeypatch):
    res = SesootConnector().fetch_by_url("https://sesooot.ir/ads/XXXXX")
    assert isinstance(res, OutOfScopeListing) and "slug" in res.reason


def test_fetch_by_url_non_ad_url(monkeypatch):
    res = SesootConnector().fetch_by_url("https://sesooot.ir/s/مشهد")
    assert isinstance(res, OutOfScopeListing) and "not a sesooot" in res.reason


# ---------------------------------------------------------------------------
# fetch_listings (scope filter + dedup + detail enrichment)
# ---------------------------------------------------------------------------

def test_fetch_listings_scope_and_dedup(monkeypatch):
    patch_html(monkeypatch)
    c = SesootConnector(request_delay=0)

    mash = make_card(cid="1")
    mash2 = make_card(code="A5ldo", slug="اجاره-زیر-زمین", cid="2")
    wide = make_card(code="WWide", slug="استان-آگهی", locality="همه محله ها", cid="3")
    other = make_card(code="OTher", slug="تبریز", province="آذربايجان شرقي",
                      locality="تبریز", cid="4")
    dup = make_card(cid="1")

    import app.ingest.sesooot_connector as conn_mod

    def fake_iter(subcat_slug, **kwargs):
        yield from [mash, other, wide, mash2, dup]

    monkeypatch.setattr(conn_mod, "iter_subcategory_cards", fake_iter)
    # province-wide card's detail page says "همه محله ها" → city stays unknown
    rent_wide = RENT_HTML.replace("محله مشهد", "همه محله ها")

    def fake_request(url, data=None, timeout=20.0):
        return rent_wide if "WWide" in url else RENT_HTML

    monkeypatch.setattr(ses, "_request", fake_request)

    yielded = list(c.fetch_listings())
    ids = [r["external_id"] for r in yielded]
    assert all(isinstance(r, dict) for r in yielded)
    assert ids == ["NHa7n", "WWide", "A5ldo"]
    assert yielded[1]["city_name"] is None
    assert yielded[1]["sesooot_locality"] == "همه محله ها"


# ---------------------------------------------------------------------------
# Optional live smoke (no network in CI by default)
# ---------------------------------------------------------------------------

def test_live_fetch_by_url():
    if os.environ.get("SESOOT_LIVE") != "1":
        import pytest
        pytest.skip("set SESOOOT_LIVE=1 to run live network smoke")
    c = SesootConnector()
    raw = c.fetch_by_url("https://sesooot.ir/ads/NHa7n/رهن-و-اجاره")
    assert isinstance(raw, dict)
    assert raw["city_name"] == "مشهد" and raw["deposit"] == 200_000_000
    out = c.fetch_by_url("https://sesooot.ir/ads/C3QmX/فروش-آپارتمان۱۸۰متری-امیرآباد")
    assert isinstance(out, OutOfScopeListing)
    assert out.reason.startswith("outside_scope_city")

