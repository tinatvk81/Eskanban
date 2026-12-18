"""Collected-catalogue personal actions: pin, hide isolation, add-to-property.

Covers the acceptance rules: shared catalogue, personal hide/pin/add state per
user, one property file per user per source listing, and zero coupling to the
agency inbox workflow.
"""

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import SourceListing
from tests.conftest import auth, login

BASE = "/api/v1/listings"


def create_source_listing(db, source="sheypoor", external_id=None, **fields):
    listing = SourceListing(
        source=source,
        external_id=external_id or uuid.uuid4().hex[:20],
        url=f"https://{source}.com/v/{uuid.uuid4().hex[:12]}",
        title="آپارتمان تستی",
        **fields,
    )
    with Session(db) as session:
        session.add(listing)
        session.commit()
        session.refresh(listing)
        session.expunge(listing)
    return listing


def inbox_count_for(db, source_listing_id) -> int:
    with db.begin() as conn:
        return conn.execute(
            text("SELECT count(*) FROM listing_inbox WHERE source_listing_id = :id"),
            {"id": source_listing_id},
        ).scalar_one()


def property_count_for(db, source_listing_id) -> int:
    with db.begin() as conn:
        return conn.execute(
            text("SELECT count(*) FROM properties WHERE source_listing_id = :id"),
            {"id": source_listing_id},
        ).scalar_one()


def collected_item(client, token, listing_id) -> dict | None:
    response = client.get(BASE + "/collected", headers=auth(token))
    assert response.status_code == 200, response.text
    for item in response.json()["items"]:
        if item["id"] == str(listing_id):
            return item
    return None


# ---------------------------------------------------------------- shared catalogue
def test_same_agency_members_see_the_same_catalogue(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("cat-shared-a")
    advisor = make_advisor(agency, name="Advisor")
    manager_token = login(client, agency["phone"])
    advisor_token = login(client, advisor["phone"])
    listing = create_source_listing(db)

    manager_view = collected_item(client, manager_token, listing.id)
    advisor_view = collected_item(client, advisor_token, listing.id)

    assert manager_view is not None
    assert advisor_view is not None
    assert manager_view["id"] == advisor_view["id"] == str(listing.id)


def test_catalogue_returns_one_row_per_source_listing_across_agencies(
    client, db, make_agency, ingestion_clean
):
    agency_a = make_agency("cat-dup-a")
    agency_b = make_agency("cat-dup-b")
    token_a = login(client, agency_a["phone"])
    token_b = login(client, agency_b["phone"])
    listing = create_source_listing(db)
    # Both agencies adopt the same listing: two inbox rows exist globally.
    assert client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token_a)).status_code == 201
    assert client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token_b)).status_code == 201

    for token in (token_a, token_b):
        response = client.get(BASE + "/collected", headers=auth(token))
        items = [i for i in response.json()["items"] if i["id"] == str(listing.id)]
        assert len(items) == 1


def test_other_agency_inbox_state_does_not_leak_or_exclude(
    client, db, make_agency, ingestion_clean
):
    agency_a = make_agency("cat-leak-a")
    agency_b = make_agency("cat-leak-b")
    token_a = login(client, agency_a["phone"])
    token_b = login(client, agency_b["phone"])
    listing = create_source_listing(db)

    # Agency B adopts its own inbox row and dismisses it.
    client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token_b))
    inbox_b = client.get(BASE, headers=auth(token_b))
    assert inbox_b.status_code == 200
    inbox_id_b = inbox_b.json()["items"][0]["id"]
    client.post(f"{BASE}/{inbox_id_b}/dismiss", headers=auth(token_b), json={"reason": "نه"})

    item_a = collected_item(client, token_a, listing.id)
    assert item_a is not None
    # Agency A never adopted: no inbox state leaks into A's view.
    assert item_a["status"] is None
    assert item_a["assigned_user_id"] is None


# ---------------------------------------------------------------- personal hide
def test_hide_is_only_own_view_manager_and_others_still_see(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("cat-hide-mgr")
    advisor = make_advisor(agency, name="Advisor")
    manager_token = login(client, agency["phone"])
    advisor_token = login(client, advisor["phone"])
    listing = create_source_listing(db)

    hidden = client.post(f"{BASE}/collected/{listing.id}/hide", headers=auth(advisor_token))
    assert hidden.status_code == 200, hidden.text

    assert collected_item(client, advisor_token, listing.id) is None
    assert collected_item(client, manager_token, listing.id) is not None


# ---------------------------------------------------------------- personal pin
def test_pin_is_per_user_and_unpin_is_isolated(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("cat-pin-a")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    manager_token = login(client, agency["phone"])
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    listing = create_source_listing(db)

    pinned = client.post(f"{BASE}/collected/{listing.id}/pin", headers=auth(token_a))
    assert pinned.status_code == 200, pinned.text
    assert pinned.json() == {"pinned": True}

    assert collected_item(client, token_a, listing.id)["is_pinned"] is True
    assert collected_item(client, token_b, listing.id)["is_pinned"] is False
    assert collected_item(client, manager_token, listing.id)["is_pinned"] is False

    # Unpin by B (no pin of their own) must not change A's pin.
    unpinned_b = client.post(f"{BASE}/collected/{listing.id}/unpin", headers=auth(token_b))
    assert unpinned_b.status_code == 200, unpinned_b.text
    assert unpinned_b.json() == {"pinned": False}
    assert collected_item(client, token_a, listing.id)["is_pinned"] is True

    # Unpin by A removes only A's pin; re-pin is idempotent.
    assert client.post(f"{BASE}/collected/{listing.id}/unpin", headers=auth(token_a)).json() == {
        "pinned": False
    }
    assert client.post(f"{BASE}/collected/{listing.id}/pin", headers=auth(token_a)).json() == {
        "pinned": True
    }
    assert collected_item(client, token_b, listing.id)["is_pinned"] is False


def test_pin_unknown_listing_returns_not_found(client, make_agency):
    agency = make_agency("cat-pin-missing")
    token = login(client, agency["phone"])
    response = client.post(f"{BASE}/collected/{uuid.uuid4()}/pin", headers=auth(token))
    assert response.status_code == 404


def test_collected_pin_never_touches_inbox_pins(
    client, db, make_agency, make_advisor, ingestion_clean
):
    agency = make_agency("cat-pin-sep")
    advisor = make_advisor(agency, name="Advisor")
    token = login(client, advisor["phone"])
    listing = create_source_listing(db)
    assert client.post(f"{BASE}/collected/{listing.id}/pin", headers=auth(token)).status_code == 200

    # Adopting afterwards still works and creates a normal inbox row.
    adopted = client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token))
    assert adopted.status_code == 201, adopted.text
    assert adopted.json()["is_pinned"] is False
    assert inbox_count_for(db, listing.id) == 1


# ---------------------------------------------------------------- add to property
def test_add_to_property_creates_own_file_once(
    client, db, make_agency, make_advisor, ingestion_clean, city_ids
):
    agency = make_agency("cat-add-a")
    advisor = make_advisor(agency, name="Advisor")
    token = login(client, advisor["phone"])
    listing = create_source_listing(db, deal_type="sale", city_id=city_ids["mashhad"])

    created = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["deal_type"] == "sale"
    assert body["city_id"] == city_ids["mashhad"]
    assert body["source"] == "sheypoor"

    # The file belongs to the current user and is visible in their files list.
    files = client.get("/api/v1/properties", headers=auth(token))
    assert files.status_code == 200, files.text
    assert files.json()["total"] == 1
    assert files.json()["items"][0]["id"] == str(body["property_id"])

    # The catalogue now reports the personal already-added state.
    item = collected_item(client, token, listing.id)
    assert item["already_added"] is True
    assert item["property_id"] == body["property_id"]

    # No inbox row was created, dismissed, pinned or assigned.
    assert inbox_count_for(db, listing.id) == 0


def test_second_add_returns_conflict_and_no_second_property(
    client, db, make_agency, ingestion_clean, city_ids
):
    agency = make_agency("cat-add-b")
    token = login(client, agency["phone"])
    listing = create_source_listing(db, deal_type="rent", city_id=city_ids["tehran"])

    first = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))
    assert first.status_code == 201, first.text
    second = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))

    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "listing_already_added"
    assert property_count_for(db, listing.id) == 1


def test_different_users_each_add_the_same_listing_once(
    client, db, make_agency, make_advisor, ingestion_clean, city_ids
):
    agency = make_agency("cat-add-c")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    manager_token = login(client, agency["phone"])
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    listing = create_source_listing(db, deal_type="sale", city_id=city_ids["neyshabur"])

    first = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token_a))
    second = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token_b))
    manager_add = client.post(
        f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(manager_token)
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert manager_add.status_code == 201, manager_add.text
    assert len({first.json()["property_id"], second.json()["property_id"],
                manager_add.json()["property_id"]}) == 3
    assert property_count_for(db, listing.id) == 3


def test_duplicate_race_is_caught_by_db_constraint_and_mapped_to_conflict(
    client, db, make_agency, ingestion_clean, city_ids, monkeypatch
):
    """Simulate the concurrent double-submit race: another request commits the
    same (owner, source_listing) property after the pre-check, so only the DB
    unique constraint can stop it; the service must map it to the same conflict."""
    from app.services import listings as svc

    agency = make_agency("cat-add-race")
    token = login(client, agency["phone"])
    listing = create_source_listing(db, deal_type="sale", city_id=city_ids["mashhad"])

    real_create = svc.create_property

    def racing_create(session, actor, values, **kwargs):
        # Emulates a parallel request that committed its property row first;
        # DB defaults fill every other column.
        session.execute(
            text(
                "INSERT INTO properties (agency_id, owner_user_id, deal_type, city_id, "
                "source_listing_id) VALUES (:a, :o, 'sale', :c, :s)"
            ),
            {
                "a": actor.agency_id,
                "o": actor.user_id,
                "c": city_ids["mashhad"],
                "s": listing.id,
            },
        )
        return real_create(session, actor, values, **kwargs)

    monkeypatch.setattr(svc, "create_property", racing_create)

    response = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "listing_already_added"
    assert property_count_for(db, listing.id) == 0


def test_missing_required_values_returns_validation_error(
    client, db, make_agency, ingestion_clean, city_ids
):
    agency = make_agency("cat-add-missing")
    token = login(client, agency["phone"])
    # No city_id and no deal_type on the collected record.
    listing = create_source_listing(db)

    empty = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))
    assert empty.status_code == 422, empty.text
    assert empty.json()["error"]["code"] == "missing_property_values"
    assert "city_id" in empty.json()["error"]["message"]
    assert "deal_type" in empty.json()["error"]["message"]
    assert property_count_for(db, listing.id) == 0

    # Supplying exactly the missing values succeeds; nothing else is fabricated.
    supplied = client.post(
        f"{BASE}/collected/{listing.id}/add-to-property",
        headers=auth(token),
        json={"city_id": city_ids["mashhad"], "deal_type": "sale"},
    )
    assert supplied.status_code == 201, supplied.text
    assert supplied.json()["deal_type"] == "sale"
    assert property_count_for(db, listing.id) == 1


def test_add_to_property_unknown_listing_returns_not_found(client, make_agency):
    agency = make_agency("cat-add-missing-listing")
    token = login(client, agency["phone"])
    response = client.post(f"{BASE}/collected/{uuid.uuid4()}/add-to-property", headers=auth(token))
    assert response.status_code == 404


def test_add_to_property_keeps_inbox_untouched_for_inbox_rows(
    client, db, make_agency, ingestion_clean, city_ids
):
    """Adding from the catalogue must not create, dismiss, pin or assign the
    agency inbox row of the same source listing."""
    agency = make_agency("cat-add-inbox")
    token = login(client, agency["phone"])
    listing = create_source_listing(db, deal_type="sale", city_id=city_ids["mashhad"])

    adopted = client.post(f"{BASE}/collected/{listing.id}/adopt", headers=auth(token))
    assert adopted.status_code == 201, adopted.text
    inbox_before = client.get(BASE, headers=auth(token)).json()
    assert inbox_before["total"] == 1
    assert inbox_before["items"][0]["status"] == "new"

    added = client.post(f"{BASE}/collected/{listing.id}/add-to-property", headers=auth(token))
    assert added.status_code == 201, added.text

    inbox_after = client.get(BASE, headers=auth(token)).json()
    assert inbox_after["total"] == 1
    assert inbox_after["items"][0]["status"] == "new"
    assert inbox_after["items"][0]["converted_property_id"] is None
