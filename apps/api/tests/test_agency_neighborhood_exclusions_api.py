import uuid

from sqlalchemy.orm import Session

from app.db.models import SourceListing
from tests.conftest import auth, login

BASE = "/api/v1/listings"


def create_source_listing(db, city_id: int, district: str | None):
    listing = SourceListing(
        source="sheypoor",
        external_id=uuid.uuid4().hex[:20],
        url=f"https://sheypoor.com/v/{uuid.uuid4().hex[:12]}",
        title="آپارتمان تستی",
        city_id=city_id,
        district=district,
    )
    with Session(db) as session:
        session.add(listing)
        session.commit()
        session.refresh(listing)
        listing_id = listing.id
    return listing_id


def test_only_manager_can_set_agency_neighborhood_exclusions(
    client, make_agency, make_advisor, city_ids
):
    agency = make_agency("exclusion-manager-only")
    advisor = make_advisor(agency, name="Exclusion advisor")
    advisor_token = login(client, advisor["phone"])

    response = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(advisor_token),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]},
    )
    assert response.status_code == 403, response.text


def test_only_manager_can_view_agency_neighborhood_exclusions(
    client, make_agency, make_advisor
):
    agency = make_agency("exclusion-view-manager-only")
    advisor = make_advisor(agency, name="Exclusion viewer advisor")
    advisor_token = login(client, advisor["phone"])

    response = client.get(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(advisor_token),
    )

    assert response.status_code == 403, response.text


def test_agency_exclusion_hides_listing_for_advisor_and_manager(
    client, db, make_agency, make_advisor, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-hides-all-roles")
    advisor = make_advisor(agency, name="Exclusion hide advisor")
    manager_token = login(client, agency["phone"])
    advisor_token = login(client, advisor["phone"])

    excluded_id = create_source_listing(db, city_ids["mashhad"], "هاشميه")
    visible_id = create_source_listing(db, city_ids["mashhad"], "هنرستان")

    saved = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(manager_token),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]},
    )
    assert saved.status_code == 200, saved.text

    for token in (manager_token, advisor_token):
        response = client.get(BASE + "/collected", headers=auth(token))
        assert response.status_code == 200, response.text
        returned_ids = {item["id"] for item in response.json()["items"]}
        assert str(excluded_id) not in returned_ids
        assert str(visible_id) in returned_ids


def test_agency_exclusion_overrides_users_own_include(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-overrides-include")
    token = login(client, agency["phone"])

    included_but_banned_id = create_source_listing(db, city_ids["mashhad"], "هاشميه")

    pref_saved = client.put(
        BASE + "/neighborhood-preferences",
        headers=auth(token),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه", "mode": "include"}]},
    )
    assert pref_saved.status_code == 200, pref_saved.text

    exclusion_saved = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(token),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]},
    )
    assert exclusion_saved.status_code == 200, exclusion_saved.text

    response = client.get(BASE + "/collected", headers=auth(token))
    returned_ids = {item["id"] for item in response.json()["items"]}
    assert str(included_but_banned_id) not in returned_ids


def test_agency_exclusions_are_isolated_per_agency(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency_a = make_agency("exclusion-isolation-a")
    agency_b = make_agency("exclusion-isolation-b")
    token_a = login(client, agency_a["phone"])
    token_b = login(client, agency_b["phone"])

    shared_district_id = create_source_listing(db, city_ids["mashhad"], "هاشميه")

    exclusion_saved = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(token_a),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]},
    )
    assert exclusion_saved.status_code == 200, exclusion_saved.text

    ids_a = {
        item["id"]
        for item in client.get(BASE + "/collected", headers=auth(token_a)).json()["items"]
    }
    ids_b = {
        item["id"]
        for item in client.get(BASE + "/collected", headers=auth(token_b)).json()["items"]
    }

    assert str(shared_district_id) not in ids_a
    assert str(shared_district_id) in ids_b


def test_listing_with_unknown_district_is_unaffected_by_exclusions(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-unknown-district")
    token = login(client, agency["phone"])

    unknown_id = create_source_listing(db, city_ids["mashhad"], None)

    exclusion_saved = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(token),
        json={"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]},
    )
    assert exclusion_saved.status_code == 200, exclusion_saved.text

    response = client.get(BASE + "/collected", headers=auth(token))
    returned_ids = {item["id"] for item in response.json()["items"]}
    assert str(unknown_id) in returned_ids


def test_duplicate_normalized_district_in_exclusions_is_rejected(client, make_agency, city_ids):
    agency = make_agency("exclusion-duplicate")
    token = login(client, agency["phone"])

    response = client.put(
        BASE + "/agency-neighborhood-exclusions",
        headers=auth(token),
        json={
            "items": [
                {"city_id": city_ids["mashhad"], "district": "قاسم‌آباد"},
                {"city_id": city_ids["mashhad"], "district": "قاسم آباد"},
            ]
        },
    )
    assert response.status_code == 422, response.text


def test_agency_exclusion_hides_existing_inbox_rows_and_restores_them(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-hides-inbox")
    token = login(client, agency["phone"])
    listing_id = create_source_listing(db, city_ids["mashhad"], "هاشميه")

    adopted = client.post(f"{BASE}/collected/{listing_id}/adopt", headers=auth(token))
    assert adopted.status_code == 201, adopted.text
    before = client.get(BASE, headers=auth(token))
    assert before.status_code == 200, before.text
    assert len(before.json()["items"]) == 1

    ban = {"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]}
    banned = client.put(BASE + "/agency-neighborhood-exclusions", headers=auth(token), json=ban)
    assert banned.status_code == 200, banned.text
    hidden = client.get(BASE, headers=auth(token))
    assert hidden.json()["items"] == []

    cleared = client.put(
        BASE + "/agency-neighborhood-exclusions", headers=auth(token), json={"items": []}
    )
    assert cleared.status_code == 200, cleared.text
    restored = client.get(BASE, headers=auth(token))
    assert len(restored.json()["items"]) == 1


def test_adopting_an_excluded_listing_is_blocked_for_every_role(
    client, db, make_agency, make_advisor, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-blocks-adopt")
    advisor = make_advisor(agency, name="Adopt advisor")
    manager_token = login(client, agency["phone"])
    advisor_token = login(client, advisor["phone"])
    listing_id = create_source_listing(db, city_ids["mashhad"], "هاشميه")

    ban = {"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]}
    banned = client.put(
        BASE + "/agency-neighborhood-exclusions", headers=auth(manager_token), json=ban
    )
    assert banned.status_code == 200, banned.text

    for token in (manager_token, advisor_token):
        response = client.post(f"{BASE}/collected/{listing_id}/adopt", headers=auth(token))
        assert response.status_code == 404, response.text


def test_add_from_link_is_refused_for_an_agency_banned_neighborhood(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("exclusion-blocks-from-link")
    token = login(client, agency["phone"])

    with Session(db) as session:
        session.add(
            SourceListing(
                source="divar",
                external_id="excluded-link-001",
                url="https://divar.ir/v/excluded-link-001",
                title="آپارتمان تستی",
                city_id=city_ids["mashhad"],
                district="هاشميه",
            )
        )
        session.commit()

    ban = {"items": [{"city_id": city_ids["mashhad"], "district": "هاشمیه"}]}
    banned = client.put(BASE + "/agency-neighborhood-exclusions", headers=auth(token), json=ban)
    assert banned.status_code == 200, banned.text

    response = client.post(
        BASE + "/from-link",
        headers=auth(token),
        json={"url": "https://divar.ir/v/excluded-link-001"},
    )
    assert response.status_code == 422, response.text
    assert client.get(BASE, headers=auth(token)).json()["items"] == []
