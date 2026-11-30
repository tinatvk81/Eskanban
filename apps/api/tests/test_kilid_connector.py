from __future__ import annotations

import json
import urllib.error
from pathlib import Path

import pytest

from app.ingest import kilid_connector
from app.ingest.kilid_connector import (
    KilidAccessDenied,
    KilidConnector,
    KilidFetchError,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ingestion" / "kilid"
CATEGORY_URL = "https://kilid.com/buy/mashhad"
DETAIL_URL = "https://kilid.com/detail/3695566"


class FakeFetcher:
    def __init__(
        self,
        pages,
        robots="User-agent: *\nAllow: /\nDisallow: /neighborhoods-preview/\n",
    ):
        self.pages = pages
        self.robots = robots
        self.calls = []

    def __call__(self, url, user_agent):
        self.calls.append(url)
        if url == "https://kilid.com/robots.txt":
            return 200, self.robots, url
        body = self.pages.get(url)
        return (200, body, url) if body is not None else (404, "", url)


def test_connector_fetches_only_allowlisted_owner_detail():
    category = (FIXTURES / "category.html").read_text()
    detail = (FIXTURES / "detail-sale.html").read_text()
    empty_category = (
        "<script>self.__next_f.push("
        + json.dumps([1, '27:{"initial":[],"totalPages":1}'])
        + ")</script>"
    )
    fetcher = FakeFetcher({
        CATEGORY_URL: category,
        "https://kilid.com/rent/mashhad": empty_category,
        DETAIL_URL: detail,
    })
    sleeps = []
    connector = KilidConnector(fetcher=fetcher, sleeper=sleeps.append, max_listings=1)

    rows = list(connector.fetch_listings())

    assert len(rows) == 1
    assert rows[0]["external_id"] == "3695566"
    assert fetcher.calls[:3] == [
        "https://kilid.com/robots.txt", CATEGORY_URL, DETAIL_URL
    ]
    assert sleeps == [2.0, 2.0, 2.0]


def test_connector_stops_if_robots_disallows_category():
    fetcher = FakeFetcher({}, robots="User-agent: *\nDisallow: /buy/\n")
    connector = KilidConnector(fetcher=fetcher, sleeper=lambda _: None)

    with pytest.raises(KilidAccessDenied, match="disallows"):
        list(connector.fetch_listings())

    assert fetcher.calls == ["https://kilid.com/robots.txt"]


def test_connector_stops_on_http_429_without_retry():
    class RateLimited(FakeFetcher):
        def __call__(self, url, user_agent):
            if url == "https://kilid.com/robots.txt":
                return super().__call__(url, user_agent)
            self.calls.append(url)
            return 429, "", url

    fetcher = RateLimited({})
    connector = KilidConnector(fetcher=fetcher, sleeper=lambda _: None)

    with pytest.raises(KilidAccessDenied, match="429"):
        list(connector.fetch_listings())


def test_connector_rejects_unapproved_hosts_paths_and_queries():
    connector = KilidConnector(fetcher=FakeFetcher({}), sleeper=lambda _: None)
    with pytest.raises(KilidFetchError):
        connector._assert_url("https://example.com/buy/mashhad")
    with pytest.raises(KilidFetchError):
        connector._assert_url("https://kilid.com/api/search")
    with pytest.raises(KilidFetchError):
        connector._assert_url("https://kilid.com/buy/mashhad?sort=price")


def test_http_fetch_reports_timeout_and_requested_url(monkeypatch):
    class TimeoutOpener:
        def open(self, request, timeout):
            assert timeout == kilid_connector.HTTP_TIMEOUT_SECONDS
            raise urllib.error.URLError(TimeoutError("timed out"))

    monkeypatch.setattr(
        kilid_connector.urllib.request,
        "build_opener",
        lambda *_handlers: TimeoutOpener(),
    )

    with pytest.raises(KilidFetchError, match=r"timed out.*https://kilid.com/robots.txt"):
        kilid_connector._http_fetch(
            "https://kilid.com/robots.txt", kilid_connector.USER_AGENT
        )


def test_http_fetch_reads_response_in_bounded_chunks(monkeypatch):
    class FakeResponse:
        status = 200

        def __init__(self):
            self.chunks = [b"User-agent: *\n", b"Allow: /\n", b""]
            self.read1_sizes = []

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read1(self, size):
            self.read1_sizes.append(size)
            return self.chunks.pop(0)

        def read(self, _size=-1):
            raise AssertionError("greedy response.read() must not be used")

        def geturl(self):
            return "https://kilid.com/robots.txt"

    response = FakeResponse()

    class FakeOpener:
        def open(self, _request, timeout):
            assert timeout == kilid_connector.HTTP_TIMEOUT_SECONDS
            return response

    monkeypatch.setattr(
        kilid_connector.urllib.request,
        "build_opener",
        lambda *_handlers: FakeOpener(),
    )

    status, body, final_url = kilid_connector._http_fetch(
        "https://kilid.com/robots.txt", kilid_connector.USER_AGENT
    )

    assert status == 200
    assert body == "User-agent: *\nAllow: /\n"
    assert final_url == "https://kilid.com/robots.txt"
    assert response.read1_sizes
    assert max(response.read1_sizes) <= 64 * 1024


def test_read_limited_rejects_payload_over_two_megabytes():
    class FakeResponse:
        def __init__(self):
            self.remaining = 2_000_001

        def read1(self, size):
            amount = min(size, self.remaining)
            self.remaining -= amount
            return b"x" * amount

    with pytest.raises(KilidFetchError, match="2 MB"):
        kilid_connector._read_limited(FakeResponse())


def test_http_fetch_retries_only_temporary_dns_failures(monkeypatch):
    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read1(self, _size):
            if self.read_done:
                return b""
            self.read_done = True
            return b"ok"

        def geturl(self):
            return "https://kilid.com/robots.txt"

    response = FakeResponse()
    response.read_done = False
    calls = []
    sleeps = []

    class FlakyDnsOpener:
        def open(self, _request, timeout):
            assert timeout == kilid_connector.HTTP_TIMEOUT_SECONDS
            calls.append(timeout)
            if len(calls) < 3:
                raise urllib.error.URLError(
                    kilid_connector.socket.gaierror(
                        getattr(kilid_connector.socket, "EAI_AGAIN", -3),
                        "Temporary failure in name resolution",
                    )
                )
            return response

    monkeypatch.setattr(
        kilid_connector.urllib.request,
        "build_opener",
        lambda *_handlers: FlakyDnsOpener(),
    )
    monkeypatch.setattr(kilid_connector.time, "sleep", sleeps.append)

    status, body, final_url = kilid_connector._http_fetch(
        "https://kilid.com/robots.txt", kilid_connector.USER_AGENT
    )

    assert (status, body, final_url) == (
        200, "ok", "https://kilid.com/robots.txt"
    )
    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]


def test_http_fetch_does_not_retry_permanent_dns_failure(monkeypatch):
    calls = []

    class BrokenDnsOpener:
        def open(self, _request, timeout):
            calls.append(timeout)
            raise urllib.error.URLError(
                kilid_connector.socket.gaierror(
                    getattr(kilid_connector.socket, "EAI_NONAME", -2),
                    "Name or service not known",
                )
            )

    monkeypatch.setattr(
        kilid_connector.urllib.request,
        "build_opener",
        lambda *_handlers: BrokenDnsOpener(),
    )

    with pytest.raises(KilidFetchError, match="Name or service not known"):
        kilid_connector._http_fetch(
            "https://kilid.com/robots.txt", kilid_connector.USER_AGENT
        )

    assert len(calls) == 1
