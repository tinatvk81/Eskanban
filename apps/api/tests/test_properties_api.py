import uuid

import pytest

from tests.conftest import auth, clear_must_change, login, next_phone

BASE = "/api/v1/properties"


def body(city_id, **overrides):
    data = {
        "deal_type": "sale",
        "city_id": city_id,
        "property_types": ["apartment"],
        "district": "وکیل‌آباد",
        "address": "بلوار وکیل‌آباد",
        "built_area_m2": 100,
        "rooms": 2,
        "price_total": 5_200_000_000,
        "owner_name": "آقای احمدی",
        "owner_phone": "09121112233",
    }
    data.update(overrides)
    return data


@pytest.fixture
def team(client, make_agency, make_advisor):
    """A manager and two advisors with tokens, plus a second agency's manager."""
    agency = make_agency(
        "api-files", plan=__import__("app.db.models", fromlist=["Plan"]).Plan.LARGE, seats=8
    )
    adv1 = make_advisor(agency, name="Advisor One")
    adv2 = make_advisor(agency, name="Advisor Two")
    other = make_agency("api-files-b", seats=3)
    return {
        "manager": login(client, agency["phone"]),
        "adv1": login(client, adv1["phone"]),
        "adv2": login(client, adv2["phone"]),
        "other": login(client, other["phone"]),
        "adv1_id": str(adv1["user_id"]),
        "adv2_id": str(adv2["user_id"]),
    }


def create(client, token, city_id, **overrides):
    res = client.post(BASE, headers=auth(token), json=body(city_id, **overrides))
    assert res.status_code == 201, res.text
    return res.json()


# --------------------------------------------------------------------------- create / read
def test_create_returns_the_full_file(client, team, city_ids):
    data = create(client, team["adv1"], city_ids["mashhad"], price_total=25_000_000_000)
    assert data["version"] == 1 and data["status"] == "active" and data["can_edit"] is True
    assert data["city"]["name"] == "مشهد" and data["city"]["province_name"] == "خراسان رضوی"
    assert data["owner"]["full_name"] == "Advisor One"
    assert data["price_total"] == 25_000_000_000 and data["price_per_m2"] == 250_000_000
    assert data["built_area_m2"] == 100.0 and data["main_area_m2"] == 100.0  # numbers, not strings
    assert data["owner_phone"] == "+989121112233" and data["is_favorite"] is False
    assert data["is_urgent_now"] is False and data["shared_with_agency"] is False
    assert "agency_id" not in data


def test_validation_errors_are_422(client, team, city_ids):
    for bad in (
        {"deal_type": "barter"},
        {"amenities": ["helipad"]},
        {"price_total": -1},
        {"ownership_dang": 9},
        {"location_url": "ftp://x"},
    ):
        res = client.post(BASE, headers=auth(team["adv1"]), json=body(city_ids["mashhad"], **bad))
        assert res.status_code == 422, bad
    unknown_city = client.post(BASE, headers=auth(team["adv1"]), json=body(99999999))
    assert (
        unknown_city.status_code == 422 and unknown_city.json()["error"]["code"] == "city_not_found"
    )
    bad_phone = client.post(
        BASE, headers=auth(team["adv1"]), json=body(city_ids["mashhad"], owner_phone="12")
    )
    assert bad_phone.status_code == 422 and bad_phone.json()["error"]["code"] == "invalid_input"


def test_authentication_is_required(client):
    assert client.get(BASE).status_code == 401
    assert client.post(BASE, json={}).status_code == 401
    assert client.get(f"{BASE}/{uuid.uuid4()}").status_code == 401


# --------------------------------------------------------------------------- visibility and roles
def test_advisors_only_see_their_own_files_and_manager_sees_all(client, team, city_ids):
    a = create(client, team["adv1"], city_ids["mashhad"], address="one")
    b = create(client, team["adv2"], city_ids["mashhad"], address="two")

    def ids(token):
        return {i["id"] for i in client.get(BASE, headers=auth(token)).json()["items"]}

    assert ids(team["adv1"]) == {a["id"]} and ids(team["adv2"]) == {b["id"]}
    assert ids(team["manager"]) == {a["id"], b["id"]} and ids(team["other"]) == set()
    assert client.get(f"{BASE}/{b['id']}", headers=auth(team["adv1"])).status_code == 404
    assert client.get(f"{BASE}/{b['id']}", headers=auth(team["other"])).status_code == 404
    assert client.get(f"{BASE}/{uuid.uuid4()}", headers=auth(team["adv1"])).status_code == 404


def test_manager_only_endpoints(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    for path, payload in (
        (f"{BASE}/{f['id']}/share", {"shared": True}),
        (f"{BASE}/{f['id']}/reassign", {"owner_user_id": team["adv2_id"]}),
        (f"{BASE}/{f['id']}/soft-delete", None),
    ):
        res = client.post(path, headers=auth(team["adv1"]), json=payload)
        assert res.status_code == 403, path
        assert res.json()["error"]["code"] == "forbidden"


def test_sharing_flow_over_http(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    shared = client.post(
        f"{BASE}/{f['id']}/share", headers=auth(team["manager"]), json={"shared": True}
    )
    assert shared.status_code == 200 and shared.json()["shared_with_agency"] is True

    seen = client.get(f"{BASE}/{f['id']}", headers=auth(team["adv2"]))
    assert seen.status_code == 200 and seen.json()["can_edit"] is False
    # The file owner and Manager may see owner contact information.
    owner_detail = client.get(f"{BASE}/{f['id']}", headers=auth(team["adv1"]))
    manager_detail = client.get(f"{BASE}/{f['id']}", headers=auth(team["manager"]))
    assert owner_detail.status_code == manager_detail.status_code == 200

    for response in (owner_detail, manager_detail):
        assert response.json()["owner_name"] == f["owner_name"]
        assert response.json()["owner_phone"] == f["owner_phone"]

    # A shared Advisor may see the file, but not the owner's contact information.
    assert seen.json()["owner_name"] is None
    assert seen.json()["owner_phone"] is None

    owner_list = client.get(BASE, headers=auth(team["adv1"])).json()["items"]
    manager_list = client.get(BASE, headers=auth(team["manager"])).json()["items"]
    shared_list = client.get(BASE, headers=auth(team["adv2"])).json()["items"]

    for items in (owner_list, manager_list):
        item = next(item for item in items if item["id"] == f["id"])
        assert item["owner_name"] == f["owner_name"]
        assert item["owner_phone"] == f["owner_phone"]

    shared_item = next(item for item in shared_list if item["id"] == f["id"])
    assert shared_item["owner_name"] is None
    assert shared_item["owner_phone"] is None

    put = client.put(
        f"{BASE}/{f['id']}",
        headers=auth(team["adv2"]),
        json=body(city_ids["mashhad"]) | {"version": 1},
    )
    assert put.status_code == 403
    assert (
        client.post(
            f"{BASE}/{f['id']}/status", headers=auth(team["adv2"]), json={"status": "closed"}
        ).status_code
        == 403
    )
    listed = client.get(BASE, headers=auth(team["adv2"])).json()["items"]
    assert [i["id"] for i in listed] == [f["id"]]


def test_reassign_and_manager_creating_for_an_advisor(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    moved = client.post(
        f"{BASE}/{f['id']}/reassign",
        headers=auth(team["manager"]),
        json={"owner_user_id": team["adv2_id"]},
    )
    assert moved.status_code == 200 and moved.json()["owner"]["full_name"] == "Advisor Two"
    assert client.get(f"{BASE}/{f['id']}", headers=auth(team["adv1"])).status_code == 404

    made = client.post(
        BASE,
        headers=auth(team["manager"]),
        json=body(city_ids["mashhad"]) | {"owner_user_id": team["adv1_id"]},
    )
    assert made.status_code == 201 and made.json()["owner"]["full_name"] == "Advisor One"
    denied = client.post(
        BASE,
        headers=auth(team["adv1"]),
        json=body(city_ids["mashhad"]) | {"owner_user_id": team["adv2_id"]},
    )
    assert denied.status_code == 403


def test_reassign_rejects_cross_agency_advisor(
    client, team, city_ids, make_agency, make_advisor
):
    foreign_agency = make_agency("api-reassign-foreign", seats=3)
    foreign_advisor = make_advisor(
        foreign_agency, name="Foreign Advisor"
    )

    f = create(client, team["adv1"], city_ids["mashhad"])

    response = client.post(
        f"{BASE}/{f['id']}/reassign",
        headers=auth(team["manager"]),
        json={"owner_user_id": str(foreign_advisor["user_id"])},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "user_not_found"

    current = client.get(
        f"{BASE}/{f['id']}",
        headers=auth(team["manager"]),
    )
    assert current.status_code == 200
    assert current.json()["owner"]["full_name"] == "Advisor One"


def test_soft_delete_hides_the_file_for_everyone(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    assert (
        client.post(f"{BASE}/{f['id']}/soft-delete", headers=auth(team["manager"])).status_code
        == 204
    )
    for token in ("manager", "adv1"):
        assert client.get(f"{BASE}/{f['id']}", headers=auth(team[token])).status_code == 404
        assert (
            client.post(
                f"{BASE}/{f['id']}/status", headers=auth(team[token]), json={"status": "active"}
            ).status_code
            == 404
        )
        assert client.get(BASE + "?status=any", headers=auth(team[token])).json()["total"] == 0


# --------------------------------------------------------------------------- update and versions
def test_update_flow_and_version_conflict(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    ok = client.put(
        f"{BASE}/{f['id']}",
        headers=auth(team["adv1"]),
        json=body(city_ids["mashhad"], rooms=3) | {"version": 1},
    )
    assert ok.status_code == 200 and ok.json()["version"] == 2 and ok.json()["rooms"] == 3

    stale = client.put(
        f"{BASE}/{f['id']}",
        headers=auth(team["adv1"]),
        json=body(city_ids["mashhad"], rooms=9) | {"version": 1},
    )
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "version_conflict"
    assert client.get(f"{BASE}/{f['id']}", headers=auth(team["adv1"])).json()["rooms"] == 3

    missing_version = client.put(
        f"{BASE}/{f['id']}", headers=auth(team["adv1"]), json=body(city_ids["mashhad"])
    )
    assert missing_version.status_code == 422


def test_status_endpoint(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    closed = client.post(
        f"{BASE}/{f['id']}/status",
        headers=auth(team["adv1"]),
        json={"status": "closed", "deal_date": "2026-09-01"},
    )
    assert (
        closed.status_code == 200
        and closed.json()["status"] == "closed"
        and closed.json()["deal_date"] == "2026-09-01"
    )
    assert client.get(BASE, headers=auth(team["adv1"])).json()["total"] == 0
    assert client.get(BASE + "?status=closed", headers=auth(team["adv1"])).json()["total"] == 1
    assert (
        client.post(
            f"{BASE}/{f['id']}/status", headers=auth(team["adv1"]), json={"status": "sold"}
        ).status_code
        == 422
    )


def test_history_endpoint(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    client.put(
        f"{BASE}/{f['id']}",
        headers=auth(team["adv1"]),
        json=body(city_ids["mashhad"], rooms=5) | {"version": 1},
    )
    history = client.get(f"{BASE}/{f['id']}/history", headers=auth(team["adv1"])).json()
    assert [h["action"] for h in history] == ["update", "create"]
    assert (
        history[0]["changes"]["rooms"] == {"from": 2, "to": 5}
        and history[0]["user"]["full_name"] == "Advisor One"
    )
    assert client.get(
        f"{BASE}/{f['id']}/history", headers=auth(team["adv2"])
    ).status_code == 404


def test_shared_advisor_history_hides_owner_contacts_without_mutating_storage(
    client, team, city_ids, db
):
    f = create(client, team["adv1"], city_ids["mashhad"])

    shared = client.post(
        f"{BASE}/{f['id']}/share",
        headers=auth(team["manager"]),
        json={"shared": True},
    )
    assert shared.status_code == 200

    updated = client.put(
        f"{BASE}/{f['id']}",
        headers=auth(team["adv1"]),
        json=body(city_ids["mashhad"], rooms=5)
        | {
            "owner_name": "خانم رضایی",
            "owner_phone": "09123334455",
            "version": shared.json()["version"],
        },
    )
    assert updated.status_code == 200

    owner_history = client.get(
        f"{BASE}/{f['id']}/history", headers=auth(team["adv1"])
    )
    manager_history = client.get(
        f"{BASE}/{f['id']}/history", headers=auth(team["manager"])
    )
    shared_history = client.get(
        f"{BASE}/{f['id']}/history", headers=auth(team["adv2"])
    )

    assert owner_history.status_code == 200
    assert manager_history.status_code == 200
    assert shared_history.status_code == 200

    for response in (owner_history, manager_history):
        changes = response.json()[0]["changes"]
        assert "owner_name" in changes
        assert "owner_phone" in changes
        assert changes["rooms"] == {"from": 2, "to": 5}

    shared_changes = shared_history.json()[0]["changes"]
    assert "owner_name" not in shared_changes
    assert "owner_phone" not in shared_changes
    assert shared_changes["rooms"] == {"from": 2, "to": 5}

    # Response filtering must not mutate the persisted JSONB audit record.
    with db.connect() as connection:
        stored_changes = connection.exec_driver_sql(
            """
            SELECT changes
            FROM property_history
            WHERE property_id = %s::uuid AND action = 'update'
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (uuid.UUID(f["id"]),),
        ).scalar_one()

    assert "owner_name" in stored_changes
    assert "owner_phone" in stored_changes
    assert stored_changes["rooms"] == {"from": 2, "to": 5}


# ------------------------------------------------------------ lists, filters, favorites
def test_list_pagination_filters_and_sorting(client, team, city_ids):
    for i in range(5):
        create(
            client,
            team["adv1"],
            city_ids["mashhad"],
            price_total=(i + 1) * 1_000_000_000,
            address=f"addr {i}",
        )
    create(
        client,
        team["adv1"],
        city_ids["tehran"],
        deal_type="rent",
        deposit=500_000_000,
        monthly_rent=20_000_000,
    )

    page = client.get(
        BASE + "?page_size=4&sort_by=price&order=asc", headers=auth(team["adv1"])
    ).json()
    assert (
        page["total"] == 6
        and page["total_pages"] == 2
        and page["page"] == 1
        and len(page["items"]) == 4
    )
    assert [i["sort_price"] for i in page["items"]][:2] == [20_000_000, 1_000_000_000]
    second = client.get(BASE + "?page_size=4&page=2", headers=auth(team["adv1"])).json()
    assert len(second["items"]) == 2

    rent = client.get(
        BASE + "?deal_type=rent&min_deposit=400000000", headers=auth(team["adv1"])
    ).json()
    assert rent["total"] == 1 and rent["items"][0]["city"]["name"] == "تهران"
    cities = client.get(f"{BASE}?city_id={city_ids['tehran']}", headers=auth(team["adv1"])).json()
    assert cities["total"] == 1
    multi = client.get(BASE + "?deal_type=rent&deal_type=sale", headers=auth(team["adv1"])).json()
    assert multi["total"] == 6
    amenity = client.get(BASE + "?amenity=elevator", headers=auth(team["adv1"])).json()
    assert amenity["total"] == 0


def test_document_dimensions_round_trip_and_filter_over_http(client, team, city_ids):
    m = city_ids["mashhad"]
    a = create(
        client,
        team["adv1"],
        m,
        document_type="official",
        deed_scope="land_and_building",
        ownership_kind="freehold",
        is_divided=True,
    )
    b = create(
        client, team["adv1"], m, deed_scope="land_only", ownership_kind="waqf", ownership_dang=3
    )
    c = create(client, team["adv1"], m)  # everything unknown
    d = create(client, team["adv1"], m, ownership_dang=6)  # explicit full ownership
    assert (a["deed_scope"], a["ownership_kind"], a["is_divided"]) == (
        "land_and_building",
        "freehold",
        True,
    )
    assert (c["deed_scope"], c["ownership_kind"], c["is_divided"]) == (None, None, None)
    assert c["ownership_dang"] is None and d["ownership_dang"] == 6

    def ids(**params):
        res = client.get(BASE, headers=auth(team["adv1"]), params=params)
        assert res.status_code == 200, res.text
        return {i["id"] for i in res.json()["items"]}

    assert ids(deed_scope="land_only") == {b["id"]}
    assert ids(deed_scope=["land_only", "land_and_building"]) == {a["id"], b["id"]}
    assert ids(ownership_kind="waqf") == {b["id"]}
    assert ids(is_divided="true") == {a["id"]}
    assert ids(max_dang=5) == {b["id"]}
    # Unknown (NULL) dang never matches: only the explicit 6 does.
    assert ids(min_dang=6) == {d["id"]}
    assert ids(document_type="official") == {a["id"]}

    # Invalid values are 422 for bodies and for query bounds.
    bad = client.post(BASE, headers=auth(team["adv1"]), json=body(m, deed_scope="roof"))
    assert bad.status_code == 422
    assert client.get(BASE, headers=auth(team["adv1"]), params={"min_dang": 7}).status_code == 422


def test_query_parameter_validation(client, team):
    h = auth(team["adv1"])
    assert client.get(BASE + "?page_size=500", headers=h).status_code == 422
    assert client.get(BASE + "?page=0", headers=h).status_code == 422
    assert client.get(BASE + "?order=sideways", headers=h).status_code == 422
    assert client.get(BASE + "?status=deleted", headers=h).status_code == 422
    bad_sort = client.get(BASE + "?sort_by=owner_phone", headers=h)
    assert bad_sort.status_code == 422 and bad_sort.json()["error"]["code"] == "invalid_input"


def test_search_over_http_with_persian_digits(client, team, city_ids):
    create(client, team["adv1"], city_ids["mashhad"], address="خیابان ۱۲ كوچه ي ۳")
    create(client, team["adv1"], city_ids["mashhad"], address="خیابان دیگر")
    found = client.get(BASE, params={"search": "۱۲ کوچه"}, headers=auth(team["adv1"])).json()
    assert found["total"] == 1


def test_favorites_over_http(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    assert client.post(f"{BASE}/{f['id']}/favorite", headers=auth(team["adv1"])).json() == {
        "is_favorite": True
    }
    assert client.get(f"{BASE}/{f['id']}", headers=auth(team["adv1"])).json()["is_favorite"] is True
    only = client.get(BASE + "?favorites_only=true", headers=auth(team["adv1"])).json()
    assert only["total"] == 1 and only["items"][0]["is_favorite"] is True
    assert client.post(f"{BASE}/{f['id']}/favorite", headers=auth(team["adv2"])).status_code == 404
    assert client.post(f"{BASE}/{f['id']}/favorite", headers=auth(team["adv1"])).json() == {
        "is_favorite": False
    }
    assert (
        client.get(BASE + "?favorites_only=true", headers=auth(team["adv1"])).json()["total"] == 0
    )


def test_similar_and_stats_over_http(client, team, city_ids):
    mine = create(client, team["adv2"], city_ids["mashhad"], owner_phone="09125556677")
    create(client, team["adv1"], city_ids["mashhad"], owner_phone="09125556677")
    rows = client.get(
        "/api/v1/properties/similar",
        params={"owner_phone": "0912 555 6677"},
        headers=auth(team["adv2"]),
    ).json()
    by_name = {r["advisor_name"]: r for r in rows}
    assert by_name["Advisor Two"]["property_id"] == mine["id"]
    assert (
        by_name["Advisor One"]["property_id"] is None
        and by_name["Advisor One"]["owner_phone"] is None
    )

    stats = client.get("/api/v1/properties/stats", headers=auth(team["manager"])).json()
    assert stats["total_active"] == 2 and stats["by_deal_type"]["sale"] == 2
    assert stats["total_files"] == 2 and stats["total_inactive"] == 0
    assert (
        client.get("/api/v1/properties/stats", headers=auth(team["other"])).json()["total_active"]
        == 0
    )
    assert (
        client.get("/api/v1/properties/stats", headers=auth(team["other"])).json()["total_files"]
        == 0
    )

from datetime import UTC, datetime, timedelta


def test_timeline_over_http(client, team, city_ids, db):
    f1 = create(client, team["adv1"], city_ids["mashhad"], address="today-1")
    f2 = create(client, team["adv1"], city_ids["mashhad"], address="yesterday-1")

    with db.connect() as connection:
        connection.exec_driver_sql(
            "UPDATE properties SET created_at = created_at - interval '1 day' WHERE id = %s::uuid",
            (uuid.UUID(f2["id"]),),
        )
        connection.commit()

    res = client.get(f"{BASE}/stats/timeline?days=7", headers=auth(team["adv1"]))
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["days"] == 7 and len(data["points"]) == 7

    counts = {p["date"]: p["count"] for p in data["points"]}
    today_str = datetime.now(UTC).date().isoformat()
    yesterday_str = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    assert counts[today_str] == 1
    assert counts[yesterday_str] == 1

    # Advisor 2 sees nothing (visibility rules apply the same as /stats).
    res_adv2 = client.get(f"{BASE}/stats/timeline?days=7", headers=auth(team["adv2"]))
    assert all(p["count"] == 0 for p in res_adv2.json()["points"])

    # Manager sees the combined total.
    res_mgr = client.get(f"{BASE}/stats/timeline?days=7", headers=auth(team["manager"]))
    mgr_counts = {p["date"]: p["count"] for p in res_mgr.json()["points"]}
    assert mgr_counts[today_str] == 1 and mgr_counts[yesterday_str] == 1

    # owner_user_id filter narrows to one advisor.
    res_filtered = client.get(
        f"{BASE}/stats/timeline?days=7&owner_user_id={team['adv1_id']}",
        headers=auth(team["manager"]),
    )
    filtered_counts = {p["date"]: p["count"] for p in res_filtered.json()["points"]}
    assert filtered_counts[today_str] == 1

    # Invalid `days` value is rejected.
    assert client.get(f"{BASE}/stats/timeline?days=5", headers=auth(team["adv1"])).status_code == 422

    # Auth required.
    assert client.get(f"{BASE}/stats/timeline").status_code == 401
    
def test_other_agency_cannot_touch_anything(client, team, city_ids):
    f = create(client, team["adv1"], city_ids["mashhad"])
    h = auth(team["other"])
    assert (
        client.put(
            f"{BASE}/{f['id']}", headers=h, json=body(city_ids["mashhad"]) | {"version": 1}
        ).status_code
        == 404
    )
    assert (
        client.post(f"{BASE}/{f['id']}/status", headers=h, json={"status": "closed"}).status_code
        == 404
    )
    assert (
        client.post(f"{BASE}/{f['id']}/share", headers=h, json={"shared": True}).status_code == 404
    )
    assert client.post(f"{BASE}/{f['id']}/soft-delete", headers=h).status_code == 404
    assert client.get(f"{BASE}/{f['id']}/history", headers=h).status_code == 404


# --------------------------------------------------------------------------- reference data
def test_vocab_is_public_and_complete(client):
    res = client.get("/api/v1/vocab")
    assert res.status_code == 200
    data = res.json()
    assert set(data) == {
        "deal_types",
        "statuses",
        "property_types",
        "amenities",
        "directions",
        "occupancy",
        "document_types",
        "deed_scopes",
        "ownership_kinds",
    }
    assert {i["key"] for i in data["deal_types"]} == {"sale", "presale", "rent", "mortgage"}
    assert len(data["property_types"]) == 13
    assert all(i["fa"] and i["en"] for items in data.values() for i in items)
    assert any(i["fa"] == "سند تک‌برگ" for i in data["document_types"])


def test_geo_endpoints(client, team, city_ids):
    h = auth(team["adv1"])
    provinces = client.get("/api/v1/geo/provinces", headers=h).json()
    assert len(provinces) == 31
    khorasan = next(p for p in provinces if p["name"] == "خراسان رضوی")
    cities = client.get(
        "/api/v1/geo/cities", params={"province_id": khorasan["id"], "q": "مشه"}, headers=h
    ).json()
    assert cities[0]["name"] == "مشهد" and cities[0]["province_name"] == "خراسان رضوی"
    assert (
        client.get("/api/v1/geo/cities", params={"q": "نيشابور"}, headers=h).json()[0]["name"]
        == "نیشابور"
    )
    create(client, team["adv1"], city_ids["mashhad"], district="سجاد")
    districts = client.get(
        "/api/v1/geo/districts",
        params={"city_id": city_ids["mashhad"], "q": "سجاد"},
        headers=h,
    ).json()
    assert "سجاد" in districts

    catalog_districts = client.get(
        "/api/v1/geo/districts",
        params={"city_id": city_ids["mashhad"], "q": "حجاب"},
        headers=h,
    ).json()
    assert "حجاب" in catalog_districts
    assert client.get("/api/v1/geo/provinces").status_code == 401


    city_detail = client.get(
        f"/api/v1/geo/cities/{city_ids['mashhad']}",
        headers=h,
    )

    assert city_detail.status_code == 200

    city_data = city_detail.json()

    assert city_data["id"] == city_ids["mashhad"]
    assert city_data["name"] == "مشهد"
    assert city_data["province_name"] == "خراسان رضوی"

    missing_city = client.get(
        "/api/v1/geo/cities/999999999",
        headers=h,
    )

    assert missing_city.status_code == 404
    assert missing_city.json()["error"]["code"] == "city_not_found"

    unauthenticated_city = client.get(
        f"/api/v1/geo/cities/{city_ids['mashhad']}",
    )

    assert unauthenticated_city.status_code == 401
# ------------------------------------------------------------ temporary-password gate
def test_temporary_password_blocks_data_endpoints_but_not_account_endpoints(
    client, make_agency, city_ids, db
):
    info = make_agency("gate", must_change=True)
    token = login(client, info["phone"])
    h = auth(token)
    for method, path in (
        ("get", BASE),
        ("get", "/api/v1/users"),
        ("get", "/api/v1/geo/provinces"),
        ("get", f"{BASE}/stats"),
    ):
        res = getattr(client, method)(path, headers=h)
        assert (
            res.status_code == 403 and res.json()["error"]["code"] == "password_change_required"
        ), path
    assert client.post(BASE, headers=h, json=body(city_ids["mashhad"])).status_code == 403
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=h,
        json={"current_password": info["password"], "new_password": "Brand-new-pass-1"},
    )
    assert changed.status_code == 204
    assert client.get(BASE, headers=h).status_code == 200


def test_advisor_created_by_a_manager_must_change_password_before_working(
    client, make_agency, city_ids, db
):
    info = make_agency("gate-advisor", seats=3)
    manager = login(client, info["phone"])
    phone = next_phone()
    created = client.post(
        "/api/v1/users",
        headers=auth(manager),
        json={"full_name": "New", "phone": phone, "role": "advisor", "password": "Temp-pass-123"},
    )
    assert created.status_code == 201
    token = login(client, phone, "Temp-pass-123")
    res = client.get(BASE, headers=auth(token))
    assert res.status_code == 403 and res.json()["error"]["code"] == "password_change_required"
    clear_must_change(db, created.json()["phone"])
    assert client.get(BASE, headers=auth(token)).status_code == 200


def test_mashhad_neighborhood_catalog_is_available_without_existing_properties(
    client, make_agency, city_ids
):
    agency = make_agency("geo-mashhad-catalog")
    token = login(client, agency["phone"])
    districts = []
    for offset in (0, 100):
        response = client.get(
            "/api/v1/geo/districts",
            params={"city_id": city_ids["mashhad"], "limit": 100, "offset": offset},
            headers=auth(token),
        )
        assert response.status_code == 200, response.text
        districts.extend(response.json())
    for name in ("حجاب", "توس", "سجادیه", "هاشمیه", "فرهنگیان", "سرافرازان"):
        assert name in districts
    assert "محله نامشخص" not in districts
