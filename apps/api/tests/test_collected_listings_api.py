import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import SourceListing
from tests.conftest import auth, login

BASE = "/api/v1/listings"


def create_source_listing(db, source="sheypoor", external_id=None):
    listing = SourceListing(
        source=source,
        external_id=external_id or uuid.uuid4().hex[:20],
        url=f"https://{source}.com/v/{uuid.uuid4().hex[:12]}",
        title="آپارتمان تستی",
    )
    with Session(db) as session:
        session.add(listing)
        session.commit()
        session.refresh(listing)
        session.expunge(listing)
    return listing


def test_collected_listings_are_visible_before_adoption(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-visible")
    token = login(client, agency["phone"])
    listing = create_source_listing(db)

    response = client.get(BASE + "/collected", headers=auth(token))

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["id"] == str(listing.id)
    assert payload["items"][0]["source"] == "sheypoor"
    assert payload["items"][0]["status"] is None


def test_collected_listings_can_be_filtered_by_source(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-filter")
    token = login(client, agency["phone"])
    create_source_listing(db, "sheypoor")
    create_source_listing(db, "divar")

    response = client.get(
        BASE + "/collected?source=sheypoor",
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total"] == 1
    assert all(item["source"] == "sheypoor" for item in payload["items"])


def test_adopting_collected_listing_is_idempotent(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-adopt")
    token = login(client, agency["phone"])
    listing = create_source_listing(db)

    first = client.post(
        f"{BASE}/collected/{listing.id}/adopt",
        headers=auth(token),
    )
    second = client.post(
        f"{BASE}/collected/{listing.id}/adopt",
        headers=auth(token),
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["source"] == "sheypoor"

    inbox = client.get(BASE, headers=auth(token))
    assert inbox.status_code == 200, inbox.text
    assert inbox.json()["total"] == 1


def test_adoption_is_isolated_per_agency(
    client, db, make_agency, ingestion_clean
):
    agency_a = make_agency("collected-isolation-a")
    agency_b = make_agency("collected-isolation-b")
    token_a = login(client, agency_a["phone"])
    token_b = login(client, agency_b["phone"])
    listing = create_source_listing(db)

    adopted_a = client.post(
        f"{BASE}/collected/{listing.id}/adopt",
        headers=auth(token_a),
    )
    assert adopted_a.status_code == 201, adopted_a.text

    collected_b = client.get(BASE + "/collected", headers=auth(token_b))
    assert collected_b.status_code == 200, collected_b.text
    item_b = collected_b.json()["items"][0]
    assert item_b["id"] == str(listing.id)
    assert item_b["status"] is None

    adopted_b = client.post(
        f"{BASE}/collected/{listing.id}/adopt",
        headers=auth(token_b),
    )
    assert adopted_b.status_code == 201, adopted_b.text
    assert adopted_b.json()["id"] != adopted_a.json()["id"]

    inbox_a = client.get(BASE, headers=auth(token_a))
    inbox_b = client.get(BASE, headers=auth(token_b))
    assert inbox_a.json()["total"] == 1
    assert inbox_b.json()["total"] == 1


def test_adopting_unknown_collected_listing_returns_not_found(
    client, make_agency
):
    agency = make_agency("collected-missing")
    token = login(client, agency["phone"])

    response = client.post(
        f"{BASE}/collected/{uuid.uuid4()}/adopt",
        headers=auth(token),
    )

    assert response.status_code == 404



def test_collected_listings_can_be_filtered_by_deal_and_property_type(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-vocab-filter")
    token = login(client, agency["phone"])

    sale = create_source_listing(db, "sheypoor")
    rent = create_source_listing(db, "divar")

    with Session(db) as session:
        sale_row = session.get(SourceListing, sale.id)
        sale_row.deal_type = "sale"
        sale_row.property_types = ["apartment", "shop"]

        rent_row = session.get(SourceListing, rent.id)
        rent_row.deal_type = "rent"
        rent_row.property_types = ["villa"]

        session.commit()

    response = client.get(
        BASE + "/collected?deal_type=sale&property_type=shop",
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["id"] == str(sale.id)

    no_match = client.get(
        BASE + "/collected?deal_type=sale&property_type=villa",
        headers=auth(token),
    )

    assert no_match.status_code == 200, no_match.text
    assert no_match.json()["total"] == 0


def test_collected_sources_endpoint_returns_registry_entries(
    client, make_agency
):
    agency = make_agency("collected-sources-registry")
    token = login(client, agency["phone"])

    response = client.get(
        BASE + "/collected/sources",
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    payload = response.json()
    keys = {item["key"] for item in payload}

    assert {"sheypoor", "divar", "ihome", "kilid"} <= keys
    assert all(
        item["label_fa"] and item["label_en"] and item["status"]
        for item in payload
    )


def test_collected_contacts_are_hidden_from_unassigned_advisor_but_visible_to_manager(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("collected-contact-privacy")
    advisor_a = make_advisor(agency, name="Assigned advisor")
    advisor_b = make_advisor(agency, name="Unassigned advisor")
    manager_token = login(client, agency["phone"])
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    listing = create_source_listing(db)
    # Add public contact values directly to the global source record.
    with db.begin() as conn:
        conn.execute(
            text(
                "UPDATE source_listings SET owner_name = :name, owner_phone = :phone WHERE id = :id"
            ),
            {"name": "Public seller", "phone": "09121112233", "id": listing.id},
        )
    adopted = client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token_a))
    assert adopted.status_code == 201, adopted.text

    unassigned = client.get(BASE + "/collected", headers=auth(token_b)).json()["items"][0]
    assigned = client.get(BASE + "/collected", headers=auth(token_a)).json()["items"][0]
    manager = client.get(BASE + "/collected", headers=auth(manager_token)).json()["items"][0]
    assert unassigned["owner_name"] is None and unassigned["owner_phone"] is None
    assert assigned["owner_name"] == "Public seller"
    assert assigned["owner_phone"] == "09121112233"
    assert manager["owner_name"] == "Public seller"
    assert manager["owner_phone"] == "09121112233"


# File: apps/api/tests/test_collected_listings_api.py
# به انتهای فایل اضافه کن:

def test_hiding_collected_listing_removes_it_from_own_view(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-hide-own")
    token = login(client, agency["phone"])
    listing = create_source_listing(db)

    before = client.get(BASE + "/collected", headers=auth(token))
    assert before.json()["total"] == 1

    hidden = client.post(
        f"{BASE}/collected/{listing.id}/hide",
        headers=auth(token),
    )
    assert hidden.status_code == 200, hidden.text

    after = client.get(BASE + "/collected", headers=auth(token))
    assert after.json()["total"] == 0


def test_hiding_collected_listing_is_idempotent(
    client, db, make_agency, ingestion_clean
):
    agency = make_agency("collected-hide-idempotent")
    token = login(client, agency["phone"])
    listing = create_source_listing(db)

    first = client.post(f"{BASE}/collected/{listing.id}/hide", headers=auth(token))
    second = client.post(f"{BASE}/collected/{listing.id}/hide", headers=auth(token))

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text


def test_hiding_collected_listing_does_not_affect_other_users(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("collected-hide-per-user")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    listing = create_source_listing(db)

    client.post(f"{BASE}/collected/{listing.id}/hide", headers=auth(token_a))

    a_view = client.get(BASE + "/collected", headers=auth(token_a))
    b_view = client.get(BASE + "/collected", headers=auth(token_b))

    assert a_view.json()["total"] == 0
    assert b_view.json()["total"] == 1


def test_hiding_unknown_collected_listing_returns_not_found(
    client, make_agency
):
    agency = make_agency("collected-hide-missing")
    token = login(client, agency["phone"])

    response = client.post(
        f"{BASE}/collected/{uuid.uuid4()}/hide",
        headers=auth(token),
    )

    assert response.status_code == 404