"""Contract tests for the nabsh2 (2nabsh.com) connector.

Uses 3 real fixture pages (saved 2026-12-25) and monkeypatches
app.ingest.nabsh2._request so nothing here touches the network. This
mirrors the structure of apps/api/tests_sesooot/test_sesooot_connector.py
(not available in this environment to copy exactly -- see the chat reply;
adjust naming/fixtures/markers here to match that file's actual
conventions once you can diff the two).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ingest import nabsh2
from app.ingest.contracts import OutOfScopeListing
from app.ingest.nabsh2_connector import Nabsh2Connector

FIXTURES = Path(__file__).parent / "fixtures"
DETAIL_HTML = (FIXTURES / "detail.html").read_text(encoding="utf-8")
SEARCH_HTML = (FIXTURES / "search.html").read_text(encoding="utf-8")


@pytest.fixture()
def connector() -> Nabsh2Connector:
    return Nabsh2Connector()


def test_source_key(connector: Nabsh2Connector) -> None:
    assert connector.source_key == "nabsh2"


def test_parse_item_from_detail_fixture() -> None:
    data = nabsh2.extract_next_data(DETAIL_HTML)
    prop = data["props"]["pageProps"]["ssrProperty"]
    detail = nabsh2.parse_item(prop)

    assert detail.id == 2569926
    assert detail.slug == "dfab4f86d18f52f5e2ccb4941318cd15"
    assert detail.city_id == 207
    assert detail.city_name == "مشهد"
    assert detail.district_name_raw == "بلوار صیاد شیرازی"
    assert detail.price == 36500000000
    assert detail.built_area_m2 == 165
    assert detail.rooms == 3
    assert detail.floor == 0
    assert detail.total_floors == 6
    assert detail.ownership_dang == 6
    assert detail.direction_raw == "north"
    # age=0 at created_at_jalali "1405/..." -> build_year 1405
    assert detail.age_years == 0
    assert detail.build_year == 1405
    # phone must stay masked, never leak as a usable number
    assert detail.owner_phone_masked == "0915xxx6957"


def test_fetch_by_url_maps_in_scope_listing(
    connector: Nabsh2Connector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(nabsh2, "_request", lambda url, timeout=20.0: DETAIL_HTML)

    result = connector.fetch_by_url("https://www.2nabsh.com/some/detail/url")

    assert not isinstance(result, OutOfScopeListing)
    assert result["source"] == "nabsh2"
    assert result["external_id"] == "2569926"
    assert result["deal_type"] == "sale"
    assert result["property_types"] == ("apartment",)
    assert result["built_area_m2"] == 165
    assert result["rooms"] == 3
    assert result["ownership_dang"] == 6
    assert result["direction"] == "north"
    # F7 requirement: owner_phone must NOT be auto-filled from a masked value
    assert result["owner_phone"] is None
    assert result["nabsh2_phone_masked"] == "0915xxx6957"
    # known facility tokens map to amenities, the rest to custom_amenities
    assert "elevator" in result["amenities"]
    assert "parking" in result["amenities"]
    assert "storage" in result["amenities"]  # warehouse -> storage
    assert "closet" in result["custom_amenities"]
    assert "district" in result["observed_fields"]


def test_fetch_by_url_rejects_other_city(
    connector: Nabsh2Connector, monkeypatch: pytest.MonkeyPatch
) -> None:
    tehran_html = DETAIL_HTML.replace('"city_id":207', '"city_id":259')
    monkeypatch.setattr(nabsh2, "_request", lambda url, timeout=20.0: tehran_html)

    result = connector.fetch_by_url("https://www.2nabsh.com/some/other/url")

    assert isinstance(result, OutOfScopeListing)
    assert result.source == "nabsh2"
    assert "outside_scope_city" in result.reason


def test_fetch_by_url_rejects_non_ad_page(
    connector: Nabsh2Connector, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A page with __NEXT_DATA__ but no ssrProperty (e.g. a listing page).
    monkeypatch.setattr(nabsh2, "_request", lambda url, timeout=20.0: SEARCH_HTML)

    result = connector.fetch_by_url("https://www.2nabsh.com/some/listing/url")

    assert isinstance(result, OutOfScopeListing)
    assert "unresolvable_url" in result.reason


def test_search_targets_confirmed_api_host_with_auth_headers() -> None:
    """2026-12-25: confirmed via real curl that the search backend is
    api.2nabsh.com (not www.2nabsh.com) and requires client-token/session
    headers; guards against regressing to the earlier wrong host/headers."""
    url = nabsh2.build_search_url(page=1, deal_type="sale", types=("apartment",))
    assert url.startswith("https://api.2nabsh.com/search/v1/properties")

    headers = nabsh2._api_headers()
    assert headers["client-token"] == "598eec18374b5"
    assert "session" in headers


def test_fetch_listings_paginates_until_empty_page(
    connector: Nabsh2Connector, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simulates the (UNVERIFIED, see nabsh2.py docstring) search API:
    one non-empty page for sale/apartment, empty everywhere else."""
    import json

    search_data = nabsh2.extract_next_data(SEARCH_HTML)
    properties = search_data["props"]["pageProps"]["ssrProperties"]["properties"]
    page1 = json.dumps({"properties": properties, "total": len(properties)})
    empty = json.dumps({"properties": [], "total": 0})

    def fake_request(url: str, timeout: float = 20.0, extra_headers: dict | None = None) -> str:
        if "deal_type=sale" in url and "types%5B%5D=apartment" in url and "page=1" in url:
            return page1
        return empty

    monkeypatch.setattr(nabsh2, "_request", fake_request)
    conn = Nabsh2Connector(deal_types=("sale", "rent"), property_types=("apartment", "office"))

    results = list(conn.fetch_listings())

    assert len(results) == len(properties)
    assert {r["external_id"] for r in results} == {str(p["id"]) for p in properties}
    assert all(r["source"] == "nabsh2" for r in results)
