import uuid

from sqlalchemy.orm import Session

from app.db.models import SourceListing
from tests.conftest import auth, login

BASE = "/api/v1/listings"


def create_source_listing(db, city_id: int, district: str):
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


def test_neighborhood_preferences_are_scoped_to_each_user(
    client, make_agency, make_advisor, city_ids
):
    agency = make_agency("neighborhood-user-scope")
    advisor = make_advisor(agency, name="Neighborhood advisor")

    manager_token = login(client, agency["phone"])
    advisor_token = login(client, advisor["phone"])
    city_id = city_ids["mashhad"]

    manager_save = client.put(
        BASE + "/neighborhood-preferences",
        headers=auth(manager_token),
        json={
            "items": [
                {"city_id": city_id, "district": "هاشمیه", "mode": "include"}
            ]
        },
    )
    advisor_save = client.put(
        BASE + "/neighborhood-preferences",
        headers=auth(advisor_token),
        json={
            "items": [
                {"city_id": city_id, "district": "قاسم‌آباد", "mode": "exclude"}
            ]
        },
    )

    assert manager_save.status_code == 200, manager_save.text
    assert advisor_save.status_code == 200, advisor_save.text

    manager_items = client.get(
        BASE + "/neighborhood-preferences",
        headers=auth(manager_token),
    ).json()["items"]

    advisor_items = client.get(
        BASE + "/neighborhood-preferences",
        headers=auth(advisor_token),
    ).json()["items"]

    assert len(manager_items) == 1
    assert manager_items[0]["district"] == "هاشمیه"
    assert manager_items[0]["mode"] == "include"

    assert len(advisor_items) == 1
    assert advisor_items[0]["district"] == "قاسم‌آباد"
    assert advisor_items[0]["mode"] == "exclude"


def test_collected_listings_apply_include_and_exclude_per_city(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("neighborhood-filtering")
    token = login(client, agency["phone"])

    hashemiyeh_id = create_source_listing(
        db, city_ids["mashhad"], "هاشميه"
    )
    ghasemabad_id = create_source_listing(
        db, city_ids["mashhad"], "قاسم آباد"
    )
    honarestan_id = create_source_listing(
        db, city_ids["mashhad"], "هنرستان"
    )
    tehran_id = create_source_listing(
        db, city_ids["tehran"], "ونک"
    )

    saved = client.put(
        BASE + "/neighborhood-preferences",
        headers=auth(token),
        json={
            "items": [
                {
                    "city_id": city_ids["mashhad"],
                    "district": "هاشمیه",
                    "mode": "include",
                },
                {
                    "city_id": city_ids["mashhad"],
                    "district": "قاسم‌آباد",
                    "mode": "exclude",
                },
            ]
        },
    )
    assert saved.status_code == 200, saved.text

    response = client.get(BASE + "/collected", headers=auth(token))

    assert response.status_code == 200, response.text
    payload = response.json()
    returned_ids = {item["id"] for item in payload["items"]}

    # Mashhad is restricted to included neighborhoods; Tehran has no rules.
    assert payload["total"] == 2
    assert returned_ids == {str(hashemiyeh_id), str(tehran_id)}
    assert str(ghasemabad_id) not in returned_ids
    assert str(honarestan_id) not in returned_ids


def test_collected_districts_are_discovered_from_source_listings(
    client, db, make_agency, city_ids, ingestion_clean
):
    agency = make_agency("neighborhood-district-discovery")
    token = login(client, agency["phone"])

    create_source_listing(db, city_ids["mashhad"], "هاشمیه")
    create_source_listing(db, city_ids["mashhad"], "هنرستان")
    create_source_listing(db, city_ids["mashhad"], "نام محله خارج از کاتالوگ")
    create_source_listing(db, city_ids["tehran"], "ونک")

    response = client.get(
        BASE + f"/collected/districts?city_id={city_ids['mashhad']}",
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    assert {"هاشمیه", "هنرستان", "نام محله خارج از کاتالوگ"}.issubset(
        set(response.json())
    )
    assert "ونک" not in response.json()


def test_duplicate_normalized_district_is_rejected(
    client, make_agency, city_ids
):
    agency = make_agency("neighborhood-duplicate")
    token = login(client, agency["phone"])

    response = client.put(
        BASE + "/neighborhood-preferences",
        headers=auth(token),
        json={
            "items": [
                {
                    "city_id": city_ids["mashhad"],
                    "district": "قاسم‌آباد",
                    "mode": "include",
                },
                {
                    "city_id": city_ids["mashhad"],
                    "district": "قاسم آباد",
                    "mode": "exclude",
                },
            ]
        },
    )

    assert response.status_code == 422, response.text


def test_collected_district_suggestions_include_curated_city_catalog(
    client, make_agency, city_ids
):
    agency = make_agency("collected-mashhad-catalog")
    token = login(client, agency["phone"])
    response = client.get(
        BASE + f"/collected/districts?city_id={city_ids['mashhad']}&q=حج",
        headers=auth(token),
    )
    assert response.status_code == 200, response.text
    assert "حجاب" in response.json()
