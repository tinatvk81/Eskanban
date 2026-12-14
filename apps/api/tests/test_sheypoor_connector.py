from __future__ import annotations

import pytest

from app.ingest.sheypoor_connector import (
    CATEGORY_URL,
    SheypoorAccessDenied,
    SheypoorConnector,
)


def _detail_html(*, category: str = "خرید و فروش خانه و آپارتمان") -> str:
    return f'''<html><head><script type="application/ld+json">{{
    "@type":"Offer","name":"آپارتمان نمونه","category":"forSale",
    "price":1000000000,"itemOffered":{{"@type":"Apartment","floorSize":{{"value":60}},
    "additionalProperty":[{{"name":"Property type (fa)","value":"آپارتمان"}}]}}
    }}</script><script type="application/ld+json">{{"@type":"BreadcrumbList",
    "itemListElement":[{{"@type":"ListItem","name":"مشهد"}},
    {{"@type":"ListItem","name":"{category}"}}]}}</script>
    </head><body><h1>آپارتمان نمونه</h1></body></html>'''


class FakeFetcher:
    def __init__(self, pages: dict[str, str], *, robots: str | None = None):
        self.pages = pages
        self.robots = robots or "User-agent: *\nAllow: /\nDisallow: /search\nDisallow: /*?\n"
        self.calls: list[str] = []

    def __call__(self, url: str, user_agent: str):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return 200, self.robots, url
        if url not in self.pages:
            return 404, "", url
        return 200, self.pages[url], url


def test_connector_fetches_category_and_public_detail_only():
    detail_url = "https://www.sheypoor.com/v/sample-123456789.html"
    fetcher = FakeFetcher(
        {CATEGORY_URL: f'<a href="{detail_url}">ad</a>', detail_url: _detail_html()}
    )
    sleeps: list[float] = []
    connector = SheypoorConnector(fetcher=fetcher, sleeper=sleeps.append, max_listings=5)

    rows = list(connector.fetch_listings())

    assert len(rows) == 1
    assert rows[0]["external_id"] == "123456789"
    assert rows[0]["seller_type"] == "unknown"
    assert fetcher.calls == ["https://www.sheypoor.com/robots.txt", CATEGORY_URL, detail_url]
    assert sleeps == [2.0, 2.0, 2.0]


def test_connector_rejects_category_when_robots_disallows_it():
    fetcher = FakeFetcher({}, robots="User-agent: *\nDisallow: /s/\n")
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)

    with pytest.raises(SheypoorAccessDenied, match="disallows"):
        list(connector.fetch_listings())
    assert fetcher.calls == ["https://www.sheypoor.com/robots.txt"]


def test_connector_stops_on_rate_limit():
    class RateLimited(FakeFetcher):
        def __call__(self, url: str, user_agent: str):
            if url.endswith("/robots.txt"):
                return super().__call__(url, user_agent)
            self.calls.append(url)
            return 429, "", url

    fetcher = RateLimited({})
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)
    with pytest.raises(SheypoorAccessDenied, match="429"):
        list(connector.fetch_listings())


def test_connector_rejects_query_urls_before_fetch():
    fetcher = FakeFetcher({})
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)
    with pytest.raises(SheypoorAccessDenied, match="query-string"):
        connector._get("https://www.sheypoor.com/v/example-123456789.html?page=2")
    assert fetcher.calls == []


def test_connector_filters_short_term_listing():
    detail_url = "https://www.sheypoor.com/v/sample-123456789.html"
    fetcher = FakeFetcher(
        {
            CATEGORY_URL: f'<a href="{detail_url}">ad</a>',
            detail_url: _detail_html(category="اجاره کوتاه مدت ویلا، سوئیت"),
        }
    )
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)
    from app.ingest.contracts import OutOfScopeListing

    rows = list(connector.fetch_listings())
    assert rows == [
        OutOfScopeListing(
            source="sheypoor",
            external_id="123456789",
            url=detail_url,
            reason="short_term_rental",
        )
    ]
