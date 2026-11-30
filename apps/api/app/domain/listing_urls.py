"""Stable, short ``external_id`` values for ads added from a link (F7 add-from-link).

``source_listings.external_id`` is ``String(120)`` while an ad URL may be up to 500
characters (a Persian slug is percent-encoded: about 6 characters per letter). Using the
whole URL as the id made long links fail with a database error (HTTP 500) and would also
create a second row for an ad the crawler later finds under its real id. This module
derives the same id the connectors use, and falls back to a short hash of host + path.
"""

from __future__ import annotations

import hashlib
import re
from urllib.parse import ParseResult, urlparse

MAX_EXTERNAL_ID_LENGTH = 120  # SourceListing.external_id is String(120)

# Must stay identical to app/ingest/sheypoor.py::_LISTING_ID_RE so that an ad added by hand
# and the same ad found by the crawler share one row (tests/test_listing_urls.py checks this).
_SHEYPOOR_ID_RE = re.compile(r"(?:-|/)(\d{6,})(?:\.html)?(?:[/?#]|$)")
# Divar ad links look like /v/<slug>/<token>. Assumption (not verified against a live page).
_DIVAR_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{4,64}")


def _hashed(parsed: ParseResult) -> str:
    host = (parsed.hostname or "").lower()
    path = parsed.path.rstrip("/")
    digest = hashlib.sha256(f"{host}{path}".encode()).hexdigest()
    return f"url-{digest[:40]}"


def external_id_from_url(source_key: str, url: str) -> str:
    """Return an id of at most MAX_EXTERNAL_ID_LENGTH characters for this ad link.

    Query strings and fragments are ignored, so the same ad pasted with tracking
    parameters maps to the same row.
    """
    parsed = urlparse(url.strip())
    candidate: str | None = None
    if source_key == "sheypoor":
        match = _SHEYPOOR_ID_RE.search(parsed.path)
        if match:
            candidate = match.group(1)
    elif source_key == "divar":
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0] == "v" and _DIVAR_TOKEN_RE.fullmatch(parts[-1]):
            candidate = parts[-1]
    if candidate and len(candidate) <= MAX_EXTERNAL_ID_LENGTH:
        return candidate
    return _hashed(parsed)
