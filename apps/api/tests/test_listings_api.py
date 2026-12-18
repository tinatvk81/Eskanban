from tests.conftest import auth, login

BASE = "/api/v1/listings"


def test_add_from_link_then_list(client, make_agency, city_ids):
    agency = make_agency("listings-a")
    token = login(client, agency["phone"])

    res = client.post(
        BASE + "/from-link",
        headers=auth(token),
        json={"url": "https://divar.ir/v/some-ad", "title": "آپارتمان ۸۰ متری"},
    )
    assert res.status_code == 201, res.text
    assert res.json()["source"] == "divar"

    res = client.get(BASE, headers=auth(token))
    assert res.status_code == 200
    assert res.json()["total"] == 1


def test_other_agency_does_not_see_listing(client, make_agency, city_ids):
    a = make_agency("listings-b1")
    b = make_agency("listings-b2")
    tok_a = login(client, a["phone"])
    tok_b = login(client, b["phone"])

    client.post(BASE + "/from-link", headers=auth(tok_a), json={"url": "https://divar.ir/v/x"})

    res = client.get(BASE, headers=auth(tok_b))
    assert res.json()["total"] == 0


def test_list_filters_by_source(client, make_agency, city_ids):
    agency = make_agency("listings-src")
    token = login(client, agency["phone"])

    client.post(BASE + "/from-link", headers=auth(token), json={"url": "https://divar.ir/v/a1"})
    client.post(BASE + "/from-link", headers=auth(token), json={"url": "https://sheypoor.com/v/a2"})

    res = client.get(BASE + "?source=divar", headers=auth(token))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["source"] == "divar"

    res = client.get(BASE + "?source=sheypoor", headers=auth(token))
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["source"] == "sheypoor"


def test_list_rejects_unknown_source(client, make_agency, city_ids):
    agency = make_agency("listings-src-bad")
    token = login(client, agency["phone"])

    res = client.get(BASE + "?source=bogus", headers=auth(token))
    assert res.status_code == 422


def test_list_search_matches_title_and_district(client, make_agency, city_ids):
    agency = make_agency("listings-q")
    token = login(client, agency["phone"])

    client.post(
        BASE + "/from-link",
        headers=auth(token),
        json={"url": "https://divar.ir/v/a1", "title": "آپارتمان ۸۰ متری سعادت‌آباد"},
    )
    client.post(
        BASE + "/from-link",
        headers=auth(token),
        json={"url": "https://divar.ir/v/a2", "title": "ویلای شمال"},
    )

    res = client.get(BASE + "?q=سعادت‌آباد", headers=auth(token))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "آپارتمان ۸۰ متری سعادت‌آباد"

    res = client.get(BASE + "?q=ویلا", headers=auth(token))
    assert res.json()["total"] == 1

    # Whitespace-only searches are ignored.
    res = client.get(BASE + "?q=%20%20", headers=auth(token))
    assert res.json()["total"] == 2
