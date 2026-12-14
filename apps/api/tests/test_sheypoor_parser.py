from __future__ import annotations

from app.ingest.contracts import OutOfScopeListing
from app.ingest.sheypoor import parse_category_html, parse_detail_html, parse_detail_observation


def _detail(
    *,
    category: str = "خرید و فروش خانه و آپارتمان",
    description: str = "آپارتمان تمیز",
    seller: str = "کاربر شیپور",
    area: int = 55,
    property_type: str = "آپارتمان",
    extra: str = "",
    city: str = "مشهد",
) -> str:
    return f'''<!doctype html><html><head><title>آگهی نمونه</title>
    <script type="application/ld+json">{{
      "@context":"https://schema.org","@type":"Offer",
      "url":"https://www.sheypoor.com/v/sample-123456789.html",
      "name":"آگهی نمونه","price":2250000000,"priceCurrency":"toman","category":"forSale",
      "itemOffered":{{"@type":"Apartment","floorSize":{{"value":{area},"unitCode":"MTK"}},
        "numberOfRooms":"2","address":{{"addressRegion":"{city}","addressLocality":"بلوار نمونه"}},
        "amenityFeature":[{{"@type":"LocationFeatureSpecification","name":"Parking","value":true}}],
        "additionalProperty":[
          {{"@type":"PropertyValue","name":"Property type (fa)","value":"{property_type}"}}]}}
    }}</script>
    <script type="application/ld+json">{{"@type":"BreadcrumbList","itemListElement":[
      {{"@type":"ListItem","position":1,"name":"خراسان رضوی"}},
      {{"@type":"ListItem","position":2,"name":"{city}"}},
      {{"@type":"ListItem","position":3,"name":"املاک"}},
      {{"@type":"ListItem","position":4,"name":"{category}"}}]}}</script>
    </head><body><h1>آگهی نمونه</h1><a href="https://www.sheypoor.com/users/abc123">{seller}</a>
    <p>توضیحات: {description}</p><p>{extra}</p><p>سلام، وقت بخیر.</p></body></html>'''


def test_category_parser_extracts_unique_listing_ids_and_urls() -> None:
    html = """<a href="/v/one-123456789.html">one</a>
    <a href="https://www.sheypoor.com/v/two-987654321.html">two</a>
    <a href="/v/one-123456789.html">duplicate</a>
    <a href="https://example.com/v/no-111111111.html">external</a>"""
    result = parse_category_html(html)
    assert result == [
        {"external_id": "123456789", "url": "https://www.sheypoor.com/v/one-123456789.html"},
        {"external_id": "987654321", "url": "https://www.sheypoor.com/v/two-987654321.html"},
    ]


def test_detail_parser_maps_public_structured_fields_and_evidence() -> None:
    result = parse_detail_html(_detail(), "https://www.sheypoor.com/v/sample-123456789.html")
    assert result is not None
    assert result["external_id"] == "123456789"
    assert result["deal_type"] == "sale"
    assert result["property_types"] == ["apartment"]
    assert result["built_area_m2"] == 55
    assert result["land_area_m2"] is None
    assert result["price_total"] == 2_250_000_000
    assert result["seller_type"] == "unknown"
    assert result["owner_name"] == "کاربر شیپور"
    assert result["field_evidence"]
    assert "description" not in result
    assert "owner_phone" not in result


def test_detail_parser_does_not_guess_built_area_for_garden() -> None:
    result = parse_detail_html(
        _detail(property_type="باغ", area=1000, description="باغ ۱۰۰۰ متری، ۸۰ متر بنا"),
        "https://www.sheypoor.com/v/sample-123456789.html",
    )
    assert result is not None
    assert result["property_types"] == ["garden"]
    assert result["land_area_m2"] == 1000
    assert result["built_area_m2"] is None


def test_detail_parser_rejects_short_term_category() -> None:
    result = parse_detail_html(
        _detail(category="اجاره کوتاه مدت ویلا، سوئیت", description="اجاره روزانه"),
        "https://www.sheypoor.com/v/sample-123456789.html",
    )
    assert result is None


def test_business_name_in_ad_description_is_agency_evidence() -> None:
    result = parse_detail_html(
        _detail(description="فروش باغ توسط املاک نمونه"),
        "https://www.sheypoor.com/v/sample-123456789.html",
    )
    assert result is not None
    assert result["seller_type"] == "agency"


def test_detail_parser_marks_only_actually_observed_fields():
    result = parse_detail_html(_detail(), "https://www.sheypoor.com/v/sample-123456789.html")
    assert result is not None
    observed = set(result["observed_fields"])
    assert {
        "url",
        "title",
        "deal_type",
        "seller_type",
        "property_types",
        "built_area_m2",
        "price_total",
    } <= observed
    assert "land_area_m2" not in observed
    assert "floor" not in observed


def test_detail_observation_identifies_explicit_short_term_listing():
    url = "https://www.sheypoor.com/v/sample-123456789.html"
    result = parse_detail_observation(
        _detail(category="اجاره کوتاه مدت ویلا، سوئیت", description="اجاره روزانه"),
        url,
    )
    assert result == OutOfScopeListing(
        source="sheypoor",
        external_id="123456789",
        url=url,
        reason="short_term_rental",
    )


def test_detail_observation_rejects_non_mashhad_city():
    url = "https://www.sheypoor.com/v/sample-123456789.html"
    result = parse_detail_observation(_detail(city="اندیشه"), url)
    assert result == OutOfScopeListing(
        source="sheypoor",
        external_id="123456789",
        url=url,
        reason="outside_mashhad_scope",
    )


def test_detail_parser_handles_list_valued_schema_type():
    """Regression test (2026-12-05 live validation): schema.org allows "@type" to be
    a list of types (e.g. ["Product", "Apartment"]) instead of a single string. This
    must not raise TypeError: unhashable type: 'list' and must still map the known
    type found in the list."""
    html = """<!doctype html><html><head><title>t</title>
    <script type="application/ld+json">{
      "@context":"https://schema.org","@type":"Offer",
      "name":"test","price":100,
      "itemOffered":{"@type":["Product","Apartment"],
        "floorSize":{"value":50,"unitCode":"MTK"}}
    }</script>
    <script type="application/ld+json">{"@type":"BreadcrumbList","itemListElement":[
      {"@type":"ListItem","position":1,"name":"مشهد"},
      {"@type":"ListItem","position":2,"name":"خرید و فروش آپارتمان"}]}</script>
    </head><body><h1>t</h1></body></html>"""
    result = parse_detail_observation(html, "https://www.sheypoor.com/v/sample-123456789.html")
    assert result is not None
    assert result["property_types"] == ["apartment"]


def test_detail_parser_handles_unknown_list_valued_schema_type():
    """A list with no recognized schema.org type must leave property_type unset,
    not raise."""
    html = """<!doctype html><html><head><title>t</title>
    <script type="application/ld+json">{
      "@context":"https://schema.org","@type":"Offer",
      "name":"test","price":100,
      "itemOffered":{"@type":["Product","SomethingElse"],
        "floorSize":{"value":50,"unitCode":"MTK"}}
    }</script>
    <script type="application/ld+json">{"@type":"BreadcrumbList","itemListElement":[
      {"@type":"ListItem","position":1,"name":"مشهد"},
      {"@type":"ListItem","position":2,"name":"خرید و فروش آپارتمان"}]}</script>
    </head><body><h1>t</h1></body></html>"""
    result = parse_detail_observation(html, "https://www.sheypoor.com/v/sample-123456789.html")
    assert result is not None
    assert result["property_types"] == []
