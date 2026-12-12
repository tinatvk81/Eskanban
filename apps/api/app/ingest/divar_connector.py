"""Polite, robots.txt-gated public-page fetcher for Divar.

The connector only reads the public Mashhad real-estate category
(`/s/mashhad/real-estate`, no query string) and its public `/v/<slug>/<token>`
detail pages. The owner approved public-page crawling on 2026-11-27 (Kenar paid
access is closed); the connector never requests robots-disallowed paths and has
no evasion of blocking. If Divar blocks us, the run stops and the source gets
disabled rather than bypassed.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from app.ingest.contracts import FetchDegraded, OutOfScopeListing
from app.ingest.divar import (
    _DETAIL_PATH_RE,
    BASE_URL,
    parse_category_html,
    parse_detail_observation,
    quoted_divar_url,
)

CATEGORY_URL = f"{BASE_URL}/s/mashhad/real-estate"
USER_AGENT = "EskanbanPublicListingReader/0.1"
DEFAULT_MAX_LISTINGS = 10
DEFAULT_DELAY_SECONDS = 2.0


class DivarFetchError(RuntimeError):
    """A public page could not be fetched safely."""


class DivarAccessDenied(DivarFetchError):
    """robots.txt or the remote server denied the requested access."""


FetchResult = tuple[int, str, str]
Fetcher = Callable[[str, str], FetchResult]
Sleeper = Callable[[float], None]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def _http_fetch(url: str, user_agent: str) -> FetchResult:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=20) as response:
            payload = response.read(2_000_001)
            if len(payload) > 2_000_000:
                raise DivarFetchError("Divar page exceeded the 2 MB response limit")
            body = payload.decode("utf-8", errors="replace")
            return response.status, body, response.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code in {403, 429}:
            raise DivarAccessDenied(f"Divar returned HTTP {exc.code}; stopping") from exc
        raise DivarFetchError(f"Divar returned HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise DivarFetchError(f"Divar request failed: {exc.reason}") from exc


class DivarConnector:
    source_key = "divar"

    def __init__(
        self,
        *,
        fetcher: Fetcher = _http_fetch,
        sleeper: Sleeper = time.sleep,
        max_listings: int = DEFAULT_MAX_LISTINGS,
        delay_seconds: float = DEFAULT_DELAY_SECONDS,
        user_agent: str = USER_AGENT,
    ) -> None:
        if not 1 <= max_listings <= DEFAULT_MAX_LISTINGS:
            raise ValueError(f"max_listings must be between 1 and {DEFAULT_MAX_LISTINGS}")
        if delay_seconds < DEFAULT_DELAY_SECONDS:
            raise ValueError(f"delay_seconds must be at least {DEFAULT_DELAY_SECONDS} seconds")
        self._fetch = fetcher
        self._sleep = sleeper
        self._max_listings = max_listings
        self._delay = delay_seconds
        self._user_agent = user_agent

    @staticmethod
    def _assert_public_divar_url(url: str) -> None:
        parsed = urlparse(url)
        try:
            has_explicit_port = parsed.port is not None
        except ValueError:
            raise DivarFetchError("refusing malformed URL authority") from None

        if (
            parsed.scheme != "https"
            or parsed.hostname != "divar.ir"
            or parsed.username is not None
            or parsed.password is not None
            or has_explicit_port
        ):
            raise DivarFetchError("refusing non-Divar or non-HTTPS URL")
        if parsed.query or parsed.fragment:
            raise DivarAccessDenied("refusing query-string or fragment URLs")

    @classmethod
    def _assert_detail_url(cls, url: str) -> None:
        parsed = urlparse(url)
        if not _DETAIL_PATH_RE.fullmatch(parsed.path):
            raise DivarFetchError("refusing non-detail URLs (expected /v/<slug>/<token>)")

    def _get(self, url: str) -> str:
        self._assert_public_divar_url(url)
        status, body, final_url = self._fetch(quoted_divar_url(url), self._user_agent)
        self._assert_public_divar_url(final_url)
        if status in {403, 429}:
            raise DivarAccessDenied(f"Divar returned HTTP {status}; stopping")
        if status != 200:
            raise DivarFetchError(f"Divar returned HTTP {status}")
        if final_url != quoted_divar_url(url):
            # Do not silently follow canonicalization or redirect chains.
            raise DivarFetchError("unexpected redirect; refusing to continue")
        self._sleep(self._delay)
        return body

    def _robots(self) -> RobotFileParser:
        robots_url = f"{BASE_URL}/robots.txt"
        status, body, final_url = self._fetch(robots_url, self._user_agent)
        if status in {403, 429}:
            raise DivarAccessDenied(f"robots.txt returned HTTP {status}; stopping")
        if status != 200 or final_url != robots_url:
            raise DivarAccessDenied("could not safely verify Divar robots.txt")
        parser = RobotFileParser(robots_url)
        parser.parse(body.splitlines())
        crawl_delay = parser.crawl_delay(self._user_agent)
        if crawl_delay is not None:
            self._delay = max(self._delay, float(crawl_delay))
        self._sleep(self._delay)
        return parser

    def fetch_listings(self):
        """Yield parsed public listings and out-of-scope signals; never writes."""
        robots = self._robots()
        category = CATEGORY_URL
        self._assert_public_divar_url(category)
        if not robots.can_fetch(self._user_agent, category):
            raise DivarAccessDenied("robots.txt disallows the category URL")

        category_html = self._get(category)
        links = parse_category_html(category_html)[: self._max_listings]
        for link in links:
            url = link["url"]
            self._assert_public_divar_url(url)
            self._assert_detail_url(url)
            if not robots.can_fetch(self._user_agent, quoted_divar_url(url)):
                continue
            detail_html = self._get(url)
            observation: dict | OutOfScopeListing | FetchDegraded | None = (
                parse_detail_observation(detail_html, url)
            )
            if observation is not None:
                yield observation
            if isinstance(observation, FetchDegraded):
                # Divar served an empty anti-bot shell: further detail requests
                # this cycle will almost certainly get the same shell. Stop
                # now instead of burning the rest of this run's quota; the
                # remaining listings are retried on the next scheduled cycle.
                break
