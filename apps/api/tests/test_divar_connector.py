"""Tests for the robots-gated Divar public-page connector (fake transport)."""

from __future__ import annotations

import json
from urllib.parse import unquote

import pytest

from app.ingest.divar_connector import (
    CATEGORY_URL,
    DivarAccessDenied,
    DivarConnector,
    DivarFetchError,
)

RENT_POST = {
    "token": "ga0vWS6A",
    "city": {"id": "3", "slug": "mashhad", "name": "مشهد"},
    "seo": {
        "webInfo": {"title": "رهن اپرتمان", "category_slug_persian": "اجارهٔ آپارتمان"},
        "breadcrumbs": [
            {"searchData": {"formData": {"category": {"str": {"value": "apartment-rent"}}}}}
        ],
    },
    "sections": {
        "LIST_DATA": [
            {
                "widgetType": "GROUP_INFO_ROW",
                "dto": {
                    "widget_type": "GROUP_INFO_ROW",
                    "data": {
                        "items": [
                            {"title": "متراژ", "value": "۷۵"},
                            {"title": "ساخت", "value": "۱۴۰۰"},
                            {"title": "اتاق", "value": "۲"},
                        ]
                    },
                },
            },
            {
                "widgetType": "UNEXPANDABLE_ROW",
                "dto": {
                    "widget_type": "UNEXPANDABLE_ROW",
                    "data": {"title": "ودیعه", "value": "‏۱,۰۰۰,۰۰۰,۰۰۰ تومان"},
                },
            },
            {
                "widgetType": "UNEXPANDABLE_ROW",
                "dto": {
                    "widget_type": "UNEXPANDABLE_ROW",
                    "data": {"title": "اجارهٔ ماهانه", "value": "‏۱,۰۰۰,۰۰۰ تومان"},
                },
            },
        ]
    },
}


def _category_html(*detail_urls: str) -> str:
    items = [{"@type": "Apartment", "url": url} for url in detail_urls]
    return (
        '<html><head><script type="application/ld+json">'
        + json.dumps(items, ensure_ascii=False)
        + "</script></head></html>"
    )


def _detail_html(post: dict) -> str:
    body = json.dumps({"currentPost": {"post": post}}, ensure_ascii=False)
    return f"<html><head><script>window.__PRELOADED_STATE__ = {body};</script></head></html>"


class FakeFetcher:
    """Matches pages by unquoted path so Persian slugs work like the live site."""

    def __init__(self, pages: dict[str, str], *, robots: str | None = None):
        self.pages = pages
        self.robots = robots or (
            "User-agent: *\nDisallow: /my-divar/*\nDisallow: /new\n"
            "Disallow: /s/*/*?*q=*\nDisallow: /adminbot\nAllow: /\n"
        )
        self.calls: list[str] = []

    def __call__(self, url: str, user_agent: str):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return 200, self.robots, url
        page = self.pages.get(url) or self.pages.get(unquote(url))
        if page is None:
            return 404, "", url
        return 200, page, url



def test_connector_rejects_limits_outside_gate():
    with pytest.raises(ValueError, match="max_listings"):
        DivarConnector(max_listings=11)

    with pytest.raises(ValueError, match="delay_seconds"):
        DivarConnector(delay_seconds=1.0)


def test_connector_rejects_url_authority_with_port_or_userinfo():
    connector = DivarConnector(
        fetcher=FakeFetcher({}),
        sleeper=lambda _seconds: None,
    )

    with pytest.raises(DivarFetchError):
        connector._assert_public_divar_url(
            "https://divar.ir:443/s/mashhad/real-estate"
        )

    with pytest.raises(DivarFetchError):
        connector._assert_public_divar_url(
            "https://user@divar.ir/s/mashhad/real-estate"
        )


def test_connector_fetches_category_and_public_details():
    detail_one = "https://divar.ir/v/رهن-اپرتمان/ga0vWS6A"
    detail_two = "https://divar.ir/v/اپارتمان-رهن-واجاره/ga6rfeT9"
    quoted_one = (
        "https://divar.ir/v/%D8%B1%D9%87%D9%86-%D8%A7%D9%BE%D8%B1%D8%AA%D9%85%D8%A7%D9%86/ga0vWS6A"
    )
    fetcher = FakeFetcher(
        {
            CATEGORY_URL: _category_html(detail_one, detail_two),
            detail_one: _detail_html(RENT_POST),
            detail_two: _detail_html({**RENT_POST, "token": "ga6rfeT9"}),
        }
    )
    sleeps: list[float] = []
    connector = DivarConnector(fetcher=fetcher, sleeper=sleeps.append, max_listings=5)

    rows = list(connector.fetch_listings())

    assert len(rows) == 2
    assert rows[0]["external_id"] == "ga0vWS6A"
    assert rows[0]["deal_type"] == "rent"
    assert rows[0]["deposit"] == 1_000_000_000
    assert rows[0]["monthly_rent"] == 1_000_000
    assert rows[0]["built_area_m2"] == 75
    # The Persian slug path is requested percent-encoded, host-only, no query string.
    assert fetcher.calls[2] == quoted_one
    assert sleeps == [2.0] * 4


def test_connector_respects_robots_disallow_for_category():
    fetcher = FakeFetcher({}, robots="User-agent: *\nDisallow: /s/\n")
    connector = DivarConnector(fetcher=fetcher, sleeper=lambda _seconds: None)

    with pytest.raises(DivarAccessDenied, match="disallows"):
        list(connector.fetch_listings())
    assert fetcher.calls == ["https://divar.ir/robots.txt"]


def test_connector_stops_on_429_without_retry():
    detail_url = "https://divar.ir/v/رهن-اپرتمان/ga0vWS6A"
    fetcher = FakeFetcher(
        {CATEGORY_URL: _category_html(detail_url), detail_url: _detail_html(RENT_POST)}
    )
    denied_calls: list[str] = []

    def rate_limited(url: str, user_agent: str):
        if url.endswith("/ga0vWS6A"):
            denied_calls.append(url)
            return 429, "", url
        return fetcher(url, user_agent)

    connector = DivarConnector(fetcher=rate_limited, sleeper=lambda _seconds: None)

    with pytest.raises(DivarAccessDenied, match="429"):
        list(connector.fetch_listings())
    assert denied_calls == [
        "https://divar.ir/v/%D8%B1%D9%87%D9%86-%D8%A7%D9%BE%D8%B1%D8%AA%D9%85%D8%A7%D9%86/ga0vWS6A"
    ]


def test_connector_refuses_non_public_urls():
    connector = DivarConnector(fetcher=FakeFetcher({}), sleeper=lambda _seconds: None)
    with pytest.raises(DivarFetchError, match="detail"):
        connector._assert_detail_url("https://divar.ir/s/mashhad/real-estate")
    with pytest.raises(DivarAccessDenied, match="query"):
        connector._assert_public_divar_url("https://divar.ir/s/mashhad/real-estate?q=آپارتمان")


def test_connector_caps_details_at_max_listings():
    detail_urls = [f"https://divar.ir/v/sample-{index}/ga0000{index}" for index in range(1, 6)]
    pages: dict[str, str] = {CATEGORY_URL: _category_html(*detail_urls)}
    for url in detail_urls:
        pages[url] = _detail_html({**RENT_POST, "token": url.split("/")[-1]})
    fetcher = FakeFetcher(pages)
    connector = DivarConnector(fetcher=fetcher, sleeper=lambda _seconds: None, max_listings=3)

    rows = list(connector.fetch_listings())

    assert [row["external_id"] for row in rows] == ["ga00001", "ga00002", "ga00003"]
    assert len(fetcher.calls) == 5  # robots, category, 3 detail pages


def test_non_mashhad_detail_yields_out_of_scope_record():
    detail_url = "https://divar.ir/v/آپارتمان-تهران/waXyz123"
    tehran_post = {
        **RENT_POST,
        "token": "waXyz123",
        "city": {"id": "1", "slug": "tehran", "name": "تهران"},
    }
    fetcher = FakeFetcher(
        {CATEGORY_URL: _category_html(detail_url), detail_url: _detail_html(tehran_post)}
    )
    connector = DivarConnector(fetcher=fetcher, sleeper=lambda _seconds: None)

    rows = list(connector.fetch_listings())

    assert len(rows) == 1
    assert rows[0].reason == "out_of_scope_city"
    assert rows[0].source == "divar"
