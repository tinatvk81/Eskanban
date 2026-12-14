from types import SimpleNamespace
from uuid import uuid4

from app.db.models import Role
from app.services import listings as service


def test_conversion_prefills_all_extracted_property_fields_and_respects_explicit_values(
    monkeypatch,
):
    listing_id = uuid4()
    property_id = uuid4()
    listing = SimpleNamespace(
        id=listing_id,
        source="sheypoor",
        url="https://www.sheypoor.com/v/sample",
        owner_name="Owner",
        owner_phone="09120000000",
        address="Address",
        location_url="https://maps.example/location",
        city_id=514,
        district="Hashemieh",
        deal_type="sale",
        property_types=["apartment"],
        land_area_m2=None,
        built_area_m2=160,
        rooms=3,
        floor=2,
        total_floors=5,
        total_units=10,
        build_year=1395,
        direction="north",
        is_corner=None,
        amenities=["elevator", "parking"],
        custom_amenities=[],
        document_type="tak_barg",
        document_note=None,
        ownership_dang=None,
        is_divided=None,
        deed_scope=None,
        ownership_kind=None,
        occupancy="vacant",
        vacate_date=None,
        price_total=12_000_000_000,
        price_per_m2=75_000_000,
        deposit=None,
        monthly_rent=None,
        convertible_options=[],
        price_note=None,
        contract_end_date=None,
        delivery_date=None,
        payment_terms=None,
    )
    inbox = SimpleNamespace(
        id=uuid4(),
        source_listing_id=listing_id,
        status="new",
        converted_property_id=None,
        assigned_user_id=uuid4(),
    )

    executed_statements = []

    session = SimpleNamespace(
        get=lambda model, _id: inbox if model.__name__ == "ListingInbox" else listing,
        execute=lambda statement: executed_statements.append(statement),
        flush=lambda: None,
    )
    captured = {}
    prop = SimpleNamespace(id=property_id, source=None, source_url=None)

    def fake_create_property(_session, _actor, values, *, owner_user_id=None):
        captured.update(values)
        captured["owner_user_id"] = owner_user_id
        return prop

    monkeypatch.setattr(service, "create_property", fake_create_property)
    result = service.convert_listing(
        session,
        actor=SimpleNamespace(role=Role.ADVISOR, user_id=inbox.assigned_user_id),
        listing_inbox_id=uuid4(),
        property_values={"city_id": 515, "deal_type": "presale"},
    )

    assert result is prop
    assert captured["built_area_m2"] == 160
    assert captured["rooms"] == 3
    assert captured["amenities"] == ["elevator", "parking"]
    assert captured["document_type"] == "tak_barg"
    assert captured["price_total"] == 12_000_000_000
    assert captured["city_id"] == 515
    assert captured["deal_type"] == "presale"
    assert captured["owner_user_id"] == inbox.assigned_user_id
    assert "is_corner" not in captured
    assert "ownership_dang" not in captured
    assert prop.source == "sheypoor"
    assert prop.source_url == listing.url
    assert inbox.status == "converted"
    assert inbox.converted_property_id == property_id
    assert len(executed_statements) == 1