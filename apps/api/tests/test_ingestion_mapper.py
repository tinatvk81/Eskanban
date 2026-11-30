import json
from datetime import date, datetime
from pathlib import Path

import pytest

from app.ingest.mapper import map_raw_listing

FIXTURES = Path(__file__).parent / "fixtures" / "ingestion"


def load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def minimal_listing(**overrides: object) -> dict[str, object]:
    return {
        "external_id": "sample-1",
        "url": "https://example.invalid/ad/1",
        **overrides,
    }


def test_maps_offline_divar_fixture_to_normalized_listing() -> None:
    result = map_raw_listing("divar", load_fixture("divar_listing.json"))

    assert result.source == "divar"
    assert result.external_id == "divar-test-1001"
    assert result.title == "آپارتمان دو خوابه"
    assert result.owner_phone == "09120000000"
    assert result.property_types == ("apartment",)
    assert result.price_total == 12_500_000_000
    assert result.posted_at == date(2026, 11, 20)
    assert result.deposit is None


def test_missing_optional_fields_are_allowed() -> None:
    result = map_raw_listing("sheypoor", minimal_listing())

    assert result.title is None
    assert result.owner_name is None
    assert result.property_types == ()
    assert result.price_total is None


@pytest.mark.parametrize("source", ["", "Divar", "a", "invalid-source", "x" * 31])
def test_rejects_invalid_source_key(source: str) -> None:
    with pytest.raises(ValueError, match="source"):
        map_raw_listing(source, minimal_listing())


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("external_id", ""),
        ("url", " "),
        ("price_total", "-100"),
        ("deposit", "not-a-number"),
        ("city_id", True),
        ("posted_at", "20-11-2026"),
        ("property_types", "apartment"),
        ("posted_at", datetime(2026, 11, 20, 12, 30)),
        ("title", "x" * 256),
        ("owner_name", "x" * 121),
        ("owner_phone", "1" * 33),
        ("address", "x" * 256),
        ("district", "x" * 81),
        ("deal_type", "x" * 21),
        ("external_id", "x" * 121),
        ("url", "https://example.invalid/" + "x" * 500),
        ("price_total", "9223372036854775808"),
        ("city_id", 2_147_483_648),
    ],
)
def test_rejects_invalid_field_values(field: str, value: object) -> None:
    with pytest.raises(ValueError):
        map_raw_listing("divar", minimal_listing(**{field: value}))


def test_accepts_ascii_and_persian_numeric_strings() -> None:
    result = map_raw_listing(
        "divar",
        minimal_listing(
            price_total="1,250,000",
            monthly_rent="۱۲۳۴۵۶",
            deposit="١٢٣٤٥",
        ),
    )

    assert result.price_total == 1_250_000
    assert result.monthly_rent == 123_456
    assert result.deposit == 12_345


def test_zero_prices_are_not_treated_as_real_prices() -> None:
    result = map_raw_listing(
        "divar",
        minimal_listing(price_total=0, deposit="۰", monthly_rent=0),
    )

    assert result.price_total is None
    assert result.deposit is None
    assert result.monthly_rent is None
    assert result.price_status == "unknown"


def test_rejects_values_outside_property_vocabulary() -> None:
    with pytest.raises(ValueError, match="property_types"):
        map_raw_listing("divar", minimal_listing(property_types=["residential"]))


def test_maps_property_attributes_and_evidence() -> None:
    result = map_raw_listing(
        "sheypoor",
        minimal_listing(
            deal_type="sale",
            property_types=["apartment"],
            built_area_m2="۱۶۰",
            rooms="3",
            floor=2,
            amenities=["elevator", "parking"],
            is_corner=False,
            ownership_dang=6,
            price_total=12_000_000,
            price_status="numeric",
            field_evidence=[{
                "field_name": "built_area_m2",
                "value": 160,
                "source_section": "description",
                "extraction_method": "semantic_parser",
                "confidence": 0.94,
            }],
        ),
    )
    assert result.built_area_m2 == 160
    assert result.rooms == 3
    assert result.amenities == ("elevator", "parking")
    assert result.observed_fields is not None and "is_corner" in result.observed_fields
    assert result.field_evidence[0].field_name == "built_area_m2"


def test_normalizes_optional_text_and_property_types() -> None:
    result = map_raw_listing(
        "divar",
        minimal_listing(
            title="  Apartment  ",
            owner_name=" ",
            property_types=[" apartment ", "apartment", "", "villa"],
        ),
    )

    assert result.title == "Apartment"
    assert result.owner_name is None
    assert result.property_types == ("apartment", "villa")


def test_accepts_date_object() -> None:
    result = map_raw_listing(
        "divar",
        minimal_listing(posted_at=date(2026, 11, 20)),
    )

    assert result.posted_at == date(2026, 11, 20)


def test_seller_type_requires_an_explicit_supported_classification() -> None:
    unknown = map_raw_listing("sheypoor", minimal_listing(owner_name="کاربر شیپور"))
    assert unknown.seller_type is None

    personal = map_raw_listing(
        "sheypoor", minimal_listing(seller_type="private_person")
    )
    assert personal.seller_type == "private_person"
    assert personal.observed_fields is not None
    assert "seller_type" in personal.observed_fields

    with pytest.raises(ValueError, match="seller_type"):
        map_raw_listing("sheypoor", minimal_listing(seller_type="person"))


def test_rejects_short_term_deal_type() -> None:
    with pytest.raises(ValueError, match="deal_type"):
        map_raw_listing("sheypoor", minimal_listing(deal_type="daily_rent"))


def test_mapper_respects_explicit_observed_fields():
    raw = {
        "external_id": "sheypoor-123456789",
        "url": "https://www.sheypoor.com/v/sample-123456789.html",
        "title": "Sample",
        "deal_type": "sale",
        "observed_fields": ["title", "deal_type"],
    }
    mapped = map_raw_listing("sheypoor", raw)
    assert mapped.observed_fields == frozenset({"title", "deal_type"})
