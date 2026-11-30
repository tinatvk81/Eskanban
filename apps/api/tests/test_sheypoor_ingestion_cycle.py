"""Offline end-to-end Sheypoor fetch -> parse -> map -> SourceListing tests."""
from __future__ import annotations

from sqlalchemy import func, select

from app.db.models import ListingInbox, SourceListing, SourceListingFieldEvidence
from app.ingest.runner import run_source
from app.ingest.sheypoor_connector import CATEGORY_URL, SheypoorConnector

DETAIL_URL = "https://www.sheypoor.com/v/apartment-sample-123456789.html"

DETAIL_HTML = '''<!doctype html>
<html><head>
<script type="application/ld+json">
{
  "@type": "Offer",
  "name": "آپارتمان نمونه",
  "category": "forSale",
  "price": 12000000000,
  "itemOffered": {
    "@type": "Apartment",
    "floorSize": {"value": 72},
    "numberOfRooms": 2,
    "additionalProperty": [
      {"name": "Property type (fa)", "value": "آپارتمان"}
    ]
  }
}
</script>
<script type="application/ld+json">
{
  "@type": "BreadcrumbList",
  "itemListElement": [
    {"@type": "ListItem", "name": "خراسان رضوی"},
    {"@type": "ListItem", "name": "مشهد"},
    {"@type": "ListItem", "name": "خرید و فروش خانه و آپارتمان"}
  ]
}
</script>
</head><body><h1>آپارتمان نمونه</h1></body></html>'''


class FakeFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.detail_html = DETAIL_HTML

    def __call__(self, url: str, _user_agent: str) -> tuple[int, str, str]:
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return 200, "User-agent: *\nAllow: /\nDisallow: /search\nDisallow: /*?\n", url
        if url == CATEGORY_URL:
            return 200, f'<a href="{DETAIL_URL}">آپارتمان نمونه</a>', url
        if url == DETAIL_URL:
            return 200, self.detail_html, url
        return 404, "", url


def test_sheypoor_connector_runs_through_runner_into_source_listing(
    ingestion_clean, system
):
    fetcher = FakeFetcher()
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)

    # Explicit factory injection is a test seam. Production CLI still enforces
    # the source status and global ingestion kill switch before connector use.
    result = run_source(
        system,
        "sheypoor",
        connector_factory=lambda: connector,
    )
    system.flush()

    assert (result.seen, result.created, result.updated) == (1, 1, 0)
    listing = system.scalars(
        select(SourceListing).where(SourceListing.source == "sheypoor")
    ).one()
    assert listing.external_id == "123456789"
    assert listing.deal_type == "sale"
    assert listing.property_types == ["apartment"]
    assert listing.built_area_m2 == 72
    assert listing.land_area_m2 is None
    assert listing.price_total == 12_000_000_000
    assert listing.seller_type == "unknown"
    assert system.scalar(select(func.count()).select_from(SourceListingFieldEvidence)) >= 1
    assert system.scalar(select(func.count()).select_from(ListingInbox)) == 0
    assert fetcher.calls == [
        "https://www.sheypoor.com/robots.txt",
        CATEGORY_URL,
        DETAIL_URL,
    ]


def test_explicit_short_term_category_marks_existing_listing_gone(
    ingestion_clean, system
):
    fetcher = FakeFetcher()
    connector = SheypoorConnector(fetcher=fetcher, sleeper=lambda _seconds: None)
    first = run_source(system, "sheypoor", connector_factory=lambda: connector)
    assert first.created == 1

    fetcher.detail_html = DETAIL_HTML.replace(
        "خرید و فروش خانه و آپارتمان",
        "اجاره کوتاه مدت ویلا، سوئیت",
    )
    second = run_source(system, "sheypoor", connector_factory=lambda: connector)
    system.flush()

    listing = system.scalars(
        select(SourceListing).where(SourceListing.source == "sheypoor")
    ).one()
    assert second.seen == 1
    assert second.marked_gone == 1
    assert listing.is_gone is True
    assert listing.gone_at is not None
    assert listing.deal_type == "sale"  # last valid extraction remains auditable

    fetcher.detail_html = DETAIL_HTML
    restored = run_source(system, "sheypoor", connector_factory=lambda: connector)
    system.refresh(listing)
    assert restored.restored == 1
    assert listing.is_gone is False and listing.gone_at is None
