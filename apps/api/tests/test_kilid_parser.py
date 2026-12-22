from __future__ import annotations

import json
from pathlib import Path

from app.ingest.kilid import parse_category_html, parse_detail_html
from app.ingest.mapper import map_raw_listing

FIXTURES = Path(__file__).parent / "fixtures" / "ingestion" / "kilid"


def test_kilid_category_extracts_detail_ids_and_page_count():
    html = (FIXTURES / "category.html").read_text()
    urls, pages = parse_category_html(html, "https://kilid.com/buy/mashhad")

    assert urls[0] == "https://kilid.com/detail/3695566"
    assert len(urls) >= 10
    assert pages == 3


def test_kilid_owner_sale_detail_maps_to_normalized_listing():
    html = (FIXTURES / "detail-sale.html").read_text()
    raw = parse_detail_html(html, "https://kilid.com/detail/3695566")

    assert isinstance(raw, dict)
    listing = map_raw_listing("kilid", raw)
    assert listing.external_id == "3695566"
    assert listing.seller_type == "private_person"
    assert listing.deal_type == "sale"
    assert listing.city_name == "مشهد"
    assert listing.district == "هاشمیه"
    assert listing.price_total == 26_800_000_000
    assert listing.built_area_m2 == 275
    assert listing.property_types == ("villa",)


def test_kilid_owner_rent_detail_maps_deposit_and_monthly_rent():
    html = (FIXTURES / "detail-rent.html").read_text()
    raw = parse_detail_html(html, "https://kilid.com/detail/3656050")

    assert isinstance(raw, dict)
    listing = map_raw_listing("kilid", raw)
    assert listing.deal_type == "rent"
    assert listing.deposit == 800_000_000
    assert listing.monthly_rent == 1_000_000
    assert listing.price_total is None


def test_kilid_rejects_detail_url_outside_allowlisted_host_and_path():
    import pytest

    html = (FIXTURES / "detail-sale.html").read_text()
    with pytest.raises(ValueError):
        parse_detail_html(html, "https://example.com/detail/3695566")


def test_kilid_category_rejects_non_mashhad_path():
    import pytest

    html = (FIXTURES / "category.html").read_text()
    with pytest.raises(ValueError):
        parse_category_html(html, "https://kilid.com/buy/tehran")


def test_kilid_agency_and_unknown_publishers_are_not_imported():
    html = (FIXTURES / "detail-sale.html").read_text()
    agency_html = html.replace(r'\"publisherKind\":\"OWNER\"', r'\"publisherKind\":\"AGENCY\"')
    unknown_html = html.replace(r'\"publisherKind\":\"OWNER\",', '')
    assert parse_detail_html(agency_html, "https://kilid.com/detail/3695566") is None
    assert parse_detail_html(unknown_html, "https://kilid.com/detail/3695566") is None


def test_kilid_rent_without_monthly_rent_is_mortgage():
    html = (FIXTURES / "detail-rent.html").read_text()
    mortgage_html = html.replace(r'\"rentToman\":1000000', r'\"rentToman\":\"$undefined\"')
    raw = parse_detail_html(mortgage_html, "https://kilid.com/detail/3656050")
    assert isinstance(raw, dict)
    listing = map_raw_listing("kilid", raw)
    assert listing.deal_type == "mortgage"
    assert listing.deposit == 800_000_000
    assert listing.monthly_rent is None

def test_kilid_detail_skips_react_listing_reference_before_actual_object():
    listing = {
        "id": "3725067",
        "publisherKind": "OWNER",
        "listingType": "BUY",
        "location": {"label": "مشهد - عبدالمطلب"},
        "title": "ویلایی دوطبقه",
        "priceToman": 11_900_000_000,
        "rentToman": "$undefined",
        "areaM2": 76,
        "rooms": 2,
        "propertyType": "VILLA",
        "specs": {},
        "features": [],
        "publishedAt": "2026-12-21T07:57:59.545Z",
    }

    rsc_chunk = (
        '0:{"listing":"$27:props:children:2:props:overlayActions:props:listing"}\n'
        f'1:{{"listing":{json.dumps(listing, ensure_ascii=False)}}}'
    )

    html = (
        '<script>self.__next_f.push('
        f'[1,{json.dumps(rsc_chunk, ensure_ascii=False)}]'
        ')</script>'
    )

    raw = parse_detail_html(
        html,
        "https://kilid.com/detail/3725067",
    )

    assert isinstance(raw, dict)
    assert raw["external_id"] == "3725067"
    assert raw["district"] == "عبدالمطلب"
    assert raw["price_total"] == 11_900_000_000
