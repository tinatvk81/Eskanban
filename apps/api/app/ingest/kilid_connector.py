"""Robots-gated, polite public-page reader for Kilid's Mashhad listings."""
from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from urllib.parse import parse_qsl, urlencode, urlparse
from urllib.robotparser import RobotFileParser

from app.ingest.kilid import BASE_URL, parse_category_html, parse_detail_html

USER_AGENT = "EskanbanPublicListingReader/0.1"
DEFAULT_MAX_LISTINGS = 10
DEFAULT_DELAY_SECONDS = 2.0
HTTP_TIMEOUT_SECONDS = 45
DNS_RETRY_ATTEMPTS = 3
DNS_RETRY_BASE_DELAY_SECONDS = 1.0
FetchResult = tuple[int, str, str]
Fetcher = Callable[[str, str], FetchResult]
Sleeper = Callable[[float], None]


class KilidFetchError(RuntimeError):
    pass


class KilidAccessDenied(KilidFetchError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def _read_limited(response, limit: int = 2_000_000) -> bytes:
    """Read a response in bounded, non-greedy chunks.

    HTTPResponse.read(large_n) may wait for the requested byte count when the
    server keeps a connection open and does not provide a Content-Length.
    read1() returns currently available data instead of trying to fill a large
    buffer, while the cumulative limit still bounds memory use.
    """
    chunks: list[bytes] = []
    total = 0
    read_chunk = response.read1 if hasattr(response, "read1") else response.read
    while True:
        chunk = read_chunk(min(64 * 1024, limit + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise KilidFetchError("Kilid page exceeded the 2 MB response limit")
        chunks.append(chunk)
    return b"".join(chunks)


def _is_temporary_dns_error(exc: BaseException) -> bool:
    """Return True only for retryable temporary resolver failures (EAI_AGAIN)."""
    reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    return (
        isinstance(reason, socket.gaierror)
        and reason.errno == getattr(socket, "EAI_AGAIN", -3)
    )


def _open_with_dns_retry(opener, request):
    """Retry temporary DNS failures only; never retry HTTP blocks or timeouts."""
    for attempt in range(1, DNS_RETRY_ATTEMPTS + 1):
        try:
            return opener.open(request, timeout=HTTP_TIMEOUT_SECONDS)
        except (urllib.error.URLError, socket.gaierror) as exc:
            if not _is_temporary_dns_error(exc) or attempt == DNS_RETRY_ATTEMPTS:
                raise
            time.sleep(DNS_RETRY_BASE_DELAY_SECONDS * attempt)


def _http_fetch(url: str, user_agent: str) -> FetchResult:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with _open_with_dns_retry(opener, request) as response:
            payload = _read_limited(response)
            return response.status, payload.decode("utf-8", "replace"), response.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code in {403, 429}:
            raise KilidAccessDenied(f"Kilid returned HTTP {exc.code}; stopping") from exc
        raise KilidFetchError(f"Kilid returned HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, (TimeoutError, socket.timeout)):
            raise KilidFetchError(
                f"Kilid request timed out after {HTTP_TIMEOUT_SECONDS}s: {url}"
            ) from exc
        raise KilidFetchError(f"Kilid request failed for {url}: {reason}") from exc
    except TimeoutError as exc:
        raise KilidFetchError(
            f"Kilid request timed out after {HTTP_TIMEOUT_SECONDS}s: {url}"
        ) from exc


class KilidConnector:
    source_key = "kilid"

    def __init__(
        self,
        *,
        fetcher: Fetcher = _http_fetch,
        sleeper: Sleeper = time.sleep,
        max_listings: int = DEFAULT_MAX_LISTINGS,
        delay_seconds: float = DEFAULT_DELAY_SECONDS,
        user_agent: str = USER_AGENT,
    ) -> None:
        if not 1 <= max_listings <= 25:
            raise ValueError("max_listings must be between 1 and 25")
        if delay_seconds < DEFAULT_DELAY_SECONDS:
            raise ValueError(f"delay_seconds must be at least {DEFAULT_DELAY_SECONDS}")
        self._fetch = fetcher
        self._sleep = sleeper
        self._max_listings = max_listings
        self._delay = delay_seconds
        self._user_agent = user_agent

    @staticmethod
    def _assert_url(url: str) -> None:
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "kilid.com"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
            or parsed.fragment
        ):
            raise KilidFetchError("refusing non-Kilid or non-HTTPS URL")
        if parsed.path not in {"/buy/mashhad", "/rent/mashhad"} and not (
            parsed.path.startswith("/detail/")
            and parsed.path.removeprefix("/detail/").rstrip("/").isdigit()
        ):
            raise KilidFetchError("refusing URL outside the approved Mashhad listing paths")
        if parsed.query:
            if parsed.path not in {"/buy/mashhad", "/rent/mashhad"}:
                raise KilidFetchError("detail URLs must not include query parameters")
            params = dict(parse_qsl(parsed.query))
            if set(params) != {"page"} or not params["page"].isdigit():
                raise KilidFetchError("refusing unsupported Kilid query parameters")

    def _get(self, url: str) -> str:
        self._assert_url(url)
        status, body, final_url = self._fetch(url, self._user_agent)
        self._assert_url(final_url)
        if status in {403, 429}:
            raise KilidAccessDenied(f"Kilid returned HTTP {status}; stopping")
        if status != 200 or final_url != url:
            raise KilidFetchError(
                f"unexpected Kilid response (HTTP {status}, redirect={final_url != url})"
            )
        self._sleep(self._delay)
        return body

    def _robots(self) -> RobotFileParser:
        robots_url = f"{BASE_URL}/robots.txt"
        status, body, final_url = self._fetch(robots_url, self._user_agent)
        if status in {403, 429} or status != 200 or final_url != robots_url:
            raise KilidAccessDenied("could not safely verify Kilid robots.txt")
        parser = RobotFileParser(robots_url)
        parser.parse(body.splitlines())
        return parser

    def fetch_listings(self):
        robots = self._robots()
        seen_urls: set[str] = set()
        for category_path in ("/buy/mashhad", "/rent/mashhad"):
            category_url = BASE_URL + category_path
            if not robots.can_fetch(self._user_agent, category_url):
                raise KilidAccessDenied(f"robots.txt disallows {category_path}")
            first_page_html = self._get(category_url)
            _, total_pages = parse_category_html(first_page_html, category_url)
            yielded = 0
            for page in range(1, total_pages + 1):
                if page == 1:
                    page_html = first_page_html
                else:
                    page_url = f"{category_url}?{urlencode({'page': page})}"
                    if not robots.can_fetch(self._user_agent, page_url):
                        raise KilidAccessDenied(f"robots.txt disallows {page_url}")
                    page_html = self._get(page_url)
                detail_urls, _ = parse_category_html(page_html, category_url)
                for detail_url in detail_urls:
                    if detail_url in seen_urls:
                        continue
                    seen_urls.add(detail_url)
                    if not robots.can_fetch(self._user_agent, detail_url):
                        continue
                    detail_html = self._get(detail_url)
                    observation = parse_detail_html(detail_html, detail_url)
                    if observation is not None:
                        yield observation
                        yielded += 1
                    if yielded >= self._max_listings:
                        break
                if yielded >= self._max_listings:
                    break
