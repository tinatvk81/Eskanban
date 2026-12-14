"""Listing ownership, per-advisor queue visibility and immutable audit history."""

import uuid

from sqlalchemy import select

from app.db.models import ListingInboxEvent, Property, SourceListing
from app.db.session import system_session
from tests.conftest import auth, login

BASE = "/api/v1/listings"


def _add(client, token, slug):
    response = client.post(
        BASE + "/from-link",
        headers=auth(token),
        json={"url": f"https://divar.ir/v/{slug}"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_add_from_link_assigns_to_creator_and_advisor_queue_is_private(
    client, make_agency, make_advisor
):
    agency = make_agency("listing-assign-create")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    manager_token = login(client, agency["phone"])

    item = _add(client, token_a, "assign-created-001")
    duplicate_from_other_advisor = client.post(
        BASE + "/from-link",
        headers=auth(token_b),
        json={"url": "https://divar.ir/v/assign-created-001"},
    )
    assert duplicate_from_other_advisor.status_code == 404
    assert item["assigned_user_id"] == str(advisor_a["user_id"])
    assert item["assigned_user_name"] == "Advisor A"

    own = client.get(BASE, headers=auth(token_a)).json()
    other = client.get(BASE, headers=auth(token_b)).json()
    manager = client.get(BASE, headers=auth(manager_token)).json()
    assert own["total"] == 1
    assert other["total"] == 0
    assert manager["total"] == 1
    manager_filtered = client.get(
        BASE,
        headers=auth(manager_token),
        params={"assigned_user_id": str(advisor_a["user_id"])},
    )
    assert manager_filtered.status_code == 200
    assert manager_filtered.json()["total"] == 1
    advisor_filter = client.get(
        BASE,
        headers=auth(token_b),
        params={"assigned_user_id": str(advisor_a["user_id"])},
    )
    assert advisor_filter.status_code == 403

    rejected = client.post(
        f"{BASE}/{item['id']}/dismiss",
        headers=auth(token_b),
        json={"reason": "not my assigned listing"},
    )
    assert rejected.status_code == 404
    assert client.get(BASE, headers=auth(token_a)).json()["items"][0]["status"] == "new"


def test_rejection_reason_and_reassignment_are_append_only_and_scoped(
    client, make_agency, make_advisor, db
):
    agency = make_agency("listing-audit-history")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    manager_token = login(client, agency["phone"])

    item = _add(client, token_a, "audit-history-001")
    rejected = client.post(
        f"{BASE}/{item['id']}/dismiss",
        headers=auth(token_a),
        json={"reason": "قیمت نامتناسب با محدوده است"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "dismissed"

    manager_history = client.get(f"{BASE}/{item['id']}/history", headers=auth(manager_token))
    assert manager_history.status_code == 200, manager_history.text
    assert len(manager_history.json()) == 1
    assert manager_history.json()[0]["event_type"] == "rejected"
    assert manager_history.json()[0]["reason"] == "قیمت نامتناسب با محدوده است"
    assert manager_history.json()[0]["actor"]["id"] == str(advisor_a["user_id"])
    assert manager_history.json()[0]["assignee"]["id"] == str(advisor_a["user_id"])

    reassigned = client.post(
        f"{BASE}/{item['id']}/assign",
        headers=auth(manager_token),
        json={"assigned_user_id": str(advisor_b["user_id"])},
    )
    assert reassigned.status_code == 200, reassigned.text
    assert reassigned.json()["assigned_user_id"] == str(advisor_b["user_id"])
    assert reassigned.json()["status"] == "new"

    # The new owner can work the item; the former owner can no longer see it.
    assert client.get(BASE, headers=auth(token_a)).json()["total"] == 0
    assert client.get(BASE, headers=auth(token_b)).json()["total"] == 1
    assert client.get(f"{BASE}/{item['id']}/history", headers=auth(token_a)).status_code == 404
    assert client.get(f"{BASE}/{item['id']}/history", headers=auth(token_b)).status_code == 200

    history = client.get(f"{BASE}/{item['id']}/history", headers=auth(manager_token))
    assert history.status_code == 200, history.text
    events = history.json()
    assert [event["event_type"] for event in events] == ["rejected", "assigned"]
    assert events[0]["reason"] == "قیمت نامتناسب با محدوده است"
    assert events[0]["assignee"]["id"] == str(advisor_a["user_id"])
    assert events[1]["previous_assignee"]["id"] == str(advisor_a["user_id"])
    assert events[1]["assignee"]["id"] == str(advisor_b["user_id"])

    with system_session(engine=db) as session:
        persisted = session.scalars(
            select(ListingInboxEvent).where(
                ListingInboxEvent.listing_inbox_id == uuid.UUID(item["id"])
            )
        ).all()
    assert len(persisted) == 2
    assert any(event.reason == "قیمت نامتناسب با محدوده است" for event in persisted)


def test_only_manager_can_reassign_and_cross_agency_target_is_hidden(
    client, make_agency, make_advisor
):
    agency_a = make_agency("listing-assign-a")
    agency_b = make_agency("listing-assign-b")
    advisor_a = make_advisor(agency_a)
    advisor_b = make_advisor(agency_b)
    token_a = login(client, advisor_a["phone"])
    manager_a = login(client, agency_a["phone"])
    item = _add(client, token_a, "assign-permissions-001")

    forbidden = client.post(
        f"{BASE}/{item['id']}/assign",
        headers=auth(token_a),
        json={"assigned_user_id": str(advisor_a["user_id"])},
    )
    assert forbidden.status_code == 403

    cross_tenant = client.post(
        f"{BASE}/{item['id']}/assign",
        headers=auth(manager_a),
        json={"assigned_user_id": str(advisor_b["user_id"])},
    )
    assert cross_tenant.status_code == 404


def test_adopt_collected_assigns_to_adopting_advisor(client, make_agency, make_advisor, db):
    agency = make_agency("listing-adopt-owner")
    advisor = make_advisor(agency, name="Adopting Advisor")
    other_advisor = make_advisor(agency, name="Other Advisor")
    token = login(client, advisor["phone"])
    other_token = login(client, other_advisor["phone"])
    source_id = uuid.uuid4()
    with system_session(engine=db) as session:
        session.add(SourceListing(
            id=source_id,
            source="divar",
            external_id="adopt-assignment-001",
            url="https://divar.ir/v/adopt-assignment-001",
        ))
        session.commit()

    adopted = client.post(f"{BASE}/collected/{source_id}/adopt", headers=auth(token))
    assert adopted.status_code == 201, adopted.text
    assert adopted.json()["assigned_user_id"] == str(advisor["user_id"])
    assert adopted.json()["assigned_user_name"] == "Adopting Advisor"
    duplicate_adopt = client.post(
        f"{BASE}/collected/{source_id}/adopt", headers=auth(other_token)
    )
    assert duplicate_adopt.status_code == 404


def test_manager_conversion_creates_property_for_assigned_advisor(
    client, make_agency, make_advisor, city_ids, db
):
    agency = make_agency("listing-convert-owner")
    advisor = make_advisor(agency, name="Property Owner Advisor")
    advisor_token = login(client, advisor["phone"])
    manager_token = login(client, agency["phone"])
    item = _add(client, advisor_token, "convert-owner-001")

    converted = client.post(
        f"{BASE}/{item['id']}/convert",
        headers=auth(manager_token),
        json={"deal_type": "sale", "city_id": city_ids["mashhad"]},
    )
    assert converted.status_code == 201, converted.text
    property_id = uuid.UUID(converted.json()["id"])
    with system_session(engine=db) as session:
        prop = session.get(Property, property_id)
        assert prop is not None
        assert prop.owner_user_id == advisor["user_id"]


def test_reassigning_one_agency_inbox_does_not_change_the_same_global_ad_in_another_agency(
    client, make_agency, make_advisor
):
    agency_a = make_agency("listing-same-ad-a")
    agency_b = make_agency("listing-same-ad-b")
    advisor_a = make_advisor(agency_a, name="Agency A advisor")
    advisor_b = make_advisor(agency_b, name="Agency B advisor")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    manager_a = login(client, agency_a["phone"])

    url = "https://divar.ir/v/same-global-ad-001"
    first = client.post(BASE + "/from-link", headers=auth(token_a), json={"url": url})
    second = client.post(BASE + "/from-link", headers=auth(token_b), json={"url": url})
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] != second.json()["id"]

    changed = client.post(
        f"{BASE}/{first.json()['id']}/assign",
        headers=auth(manager_a),
        json={"assigned_user_id": str(agency_a["manager_id"])},
    )
    assert changed.status_code == 200, changed.text

    agency_b_item = client.get(BASE, headers=auth(token_b)).json()["items"][0]
    assert agency_b_item["id"] == second.json()["id"]
    assert agency_b_item["assigned_user_id"] == str(advisor_b["user_id"])
    assert agency_b_item["status"] == "new"


def test_pins_are_personal_private_and_sort_first(client, make_agency, make_advisor):
    agency = make_agency("listing-personal-pins")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    manager_token = login(client, agency["phone"])

    first = _add(client, token_a, "personal-pin-first")
    second = _add(client, token_a, "personal-pin-second")
    other = _add(client, token_b, "personal-pin-other")

    pinned = client.post(f"{BASE}/{first['id']}/pin", headers=auth(token_a))
    assert pinned.status_code == 200, pinned.text
    assert pinned.json()["is_pinned"] is True

    own = client.get(BASE, headers=auth(token_a)).json()
    assert own["items"][0]["id"] == first["id"]
    assert own["items"][0]["is_pinned"] is True
    assert all(item["id"] != other["id"] for item in own["items"])

    assert client.post(f"{BASE}/{first['id']}/pin", headers=auth(token_b)).status_code == 404
    assert client.post(f"{BASE}/{first['id']}/unpin", headers=auth(token_b)).status_code == 404
    assert client.post(f"{BASE}/{second['id']}/pin", headers=auth(manager_token)).status_code == 403

    unpinned = client.post(f"{BASE}/{first['id']}/unpin", headers=auth(token_a))
    assert unpinned.status_code == 200, unpinned.text
    assert unpinned.json()["is_pinned"] is False
    assert client.get(BASE, headers=auth(token_a)).json()["items"][0]["id"] == second["id"]


def test_reassignment_does_not_transfer_an_advisors_pin(client, make_agency, make_advisor):
    agency = make_agency("listing-pin-reassignment")
    advisor_a = make_advisor(agency, name="Advisor A")
    advisor_b = make_advisor(agency, name="Advisor B")
    token_a = login(client, advisor_a["phone"])
    token_b = login(client, advisor_b["phone"])
    manager_token = login(client, agency["phone"])
    item = _add(client, token_a, "pin-reassigned-item")
    assert client.post(f"{BASE}/{item['id']}/pin", headers=auth(token_a)).status_code == 200
    reassigned = client.post(
        f"{BASE}/{item['id']}/assign",
        headers=auth(manager_token),
        json={"assigned_user_id": str(advisor_b["user_id"])},
    )
    assert reassigned.status_code == 200, reassigned.text
    assert client.get(BASE, headers=auth(token_b)).json()["items"][0]["is_pinned"] is False
