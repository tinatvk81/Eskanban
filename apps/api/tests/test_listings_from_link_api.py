"""API-level tests for POST /api/v1/listings/from-link (F7 add-from-link).

Until now nothing exercised this endpoint against the real database, which is how a link longer
than the 120-character ``external_id`` column could return HTTP 500 while the suite stayed green.
"""

from urllib.parse import quote

import pytest
from sqlalchemy.exc import DBAPIError

from app.services import listings as listings_service

SLUG = "آپارتمان-۱۲۰-متری-در-وکیل-آباد-مشهد-"
LONG_URL = f"https://www.sheypoor.com/v/{quote(SLUG)}123456789.html"  # > 120, < 500 characters


def _headers(client, agency) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login", json={"phone": agency["phone"], "password": agency["password"]}
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _add(client, headers, url):
    return client.post("/api/v1/listings/from-link", json={"url": url}, headers=headers)


def test_the_long_test_link_really_is_longer_than_the_column():
    assert 120 < len(LONG_URL) < 500


def test_short_link_is_added(client, make_agency, ingestion_clean):
    headers = _headers(client, make_agency("addlinka"))
    res = _add(client, headers, "https://www.sheypoor.com/v/sample-12345678.html")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["source"] == "sheypoor"
    assert body["external_id"] == "12345678"
    assert body["status"] == "new"


def test_long_percent_encoded_link_is_added(client, make_agency, ingestion_clean):
    headers = _headers(client, make_agency("addlinka"))
    res = _add(client, headers, LONG_URL)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["external_id"] == "123456789"
    assert body["url"] == LONG_URL


def test_same_ad_added_twice_stays_one_row(client, make_agency, ingestion_clean):
    headers = _headers(client, make_agency("addlinka"))
    first = _add(client, headers, LONG_URL)
    second = _add(client, headers, LONG_URL + "?utm_source=telegram")
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    page = client.get("/api/v1/listings", headers=headers)
    assert page.status_code == 200, page.text
    assert page.json()["total"] == 1


def test_unknown_site_is_rejected(client, make_agency, ingestion_clean):
    headers = _headers(client, make_agency("addlinka"))
    res = _add(client, headers, "https://example.com/v/abc-1234567.html")
    assert res.status_code in (400, 422), res.text


def test_two_agencies_adding_the_same_ad_each_get_their_own_inbox_row(
    client, make_agency, ingestion_clean
):
    headers_a = _headers(client, make_agency("addlinka"))
    headers_b = _headers(client, make_agency("addlinkb"))
    a = _add(client, headers_a, LONG_URL)
    b = _add(client, headers_b, LONG_URL)
    assert a.status_code == 201, a.text
    assert b.status_code == 201, b.text
    assert a.json()["id"] != b.json()["id"]
    for headers in (headers_a, headers_b):
        page = client.get("/api/v1/listings", headers=headers).json()
        assert page["total"] == 1


def test_using_the_whole_url_as_external_id_overflows_the_column(
    client, make_agency, ingestion_clean, monkeypatch
):
    """Why external_id_from_url exists: the old code stored the URL itself (up to 500 characters)
    in a String(120) column, which surfaced to the browser as HTTP 500."""
    headers = _headers(client, make_agency("addlinka"))
    monkeypatch.setattr(listings_service, "external_id_from_url", lambda _key, url: url)
    with pytest.raises(DBAPIError):
        _add(client, headers, LONG_URL)
