"""Offline end-to-end Divar fetch -> parse -> map -> SourceListing tests."""

from __future__ import annotations

import json

from sqlalchemy import func, select

from app.db.models import ListingInbox, SourceListing, SourceListingFieldEvidence
from app.ingest.divar_connector import CATEGORY_URL, DivarConnector
from app.ingest.runner import run_source

DETAIL_URL = "https://divar.ir/v/رهن-اپرتمان/ga0vWS6A"

RENT_POST = {
    "token": "ga0vWS6A",
    "city": {"id": "3", "slug": "mashhad", "name": "مشهد"},
    "seo": {
        "webInfo": {
            "title": "رهن اپرتمان",
            "district_persian": "شهرک بهارستان",
            "city_persian": "مشهد",
            "category_slug_persian": "اجارهٔ آپارتمان",
        },
        "breadcrumbs": [
            {"searchData": {"formData": {"category": {"str": {"value": "apartment-rent"}}}}}
        ],
    },
    "sections": {
        "TITLE": [
            {
                "widgetType": "EXPANDABLE_SECTION",
                "dto": {
                    "widget_type": "EXPANDABLE_SECTION",
                    "data": {
                        "widget_list": [
                            {
                                "widget_type": "DESCRIPTION_ROW",
                                "data": {"text": "انتشار آگهی: ۳ آذر ۱۴۰۵، ۱۹:۲۶"},
                            }
                        ],
                        "title": "۳ روز پیش در مشهد، شهرک بهارستان",
                    },
                },
            }
        ],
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
            {
                "widgetType": "GROUP_FEATURE_ROW",
                "dto": {
                    "widget_type": "GROUP_FEATURE_ROW",
                    "data": {
                        "items": [
                            {"title": "آسانسور", "available": True},
                            {"title": "پارکینگ", "available": True},
                            {"title": "انباری", "available": True},
                        ]
                    },
                },
            },
        ],
    },
}


def _detail_html(post: dict) -> str:
    body = json.dumps({"currentPost": {"post": post}}, ensure_ascii=False)
    return f"<html><head><script>window.__PRELOADED_STATE__ = {body};</script></head></html>"


class FakeFetcher:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.detail_post = RENT_POST

    def __call__(self, url: str, _user_agent: str) -> tuple[int, str, str]:
        from urllib.parse import unquote

        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return (
                200,
                "User-agent: *\nDisallow: /my-divar/*\nDisallow: /new\n"
                "Disallow: /s/*/*?*q=*\nDisallow: /adminbot\nAllow: /\n",
                url,
            )
        if url == CATEGORY_URL:
            category = (
                '<html><head><script type="application/ld+json">'
                + json.dumps([{"@type": "Apartment", "url": DETAIL_URL}], ensure_ascii=False)
                + "</script></head></html>"
            )
            return 200, category, url
        if unquote(url) == DETAIL_URL:
            return 200, _detail_html(self.detail_post), url
        return 404, "", url


def test_divar_connector_runs_through_runner_into_source_listing(ingestion_clean, system):
    fetcher = FakeFetcher()
    connector = DivarConnector(fetcher=fetcher, sleeper=lambda _seconds: None)

    # Explicit factory injection is a test seam. Production CLI still enforces
    # the source status and global ingestion kill switch before connector use.
    result = run_source(
        system,
        "divar",
        connector_factory=lambda: connector,
    )
    system.flush()

    assert (result.seen, result.created, result.updated) == (1, 1, 0)
    listing = system.scalars(select(SourceListing).where(SourceListing.source == "divar")).one()
    assert listing.external_id == "ga0vWS6A"
    assert listing.deal_type == "rent"
    assert listing.property_types == ["apartment"]
    assert listing.built_area_m2 == 75
    assert listing.land_area_m2 is None
    assert listing.deposit == 1_000_000_000
    assert listing.monthly_rent == 1_000_000
    assert listing.posted_at is not None
    assert listing.seller_type == "unknown"
    assert system.scalar(select(func.count()).select_from(SourceListingFieldEvidence)) >= 1
    assert system.scalar(select(func.count()).select_from(ListingInbox)) == 0


def test_short_term_category_marks_existing_divar_listing_gone(ingestion_clean, system):
    fetcher = FakeFetcher()
    connector = DivarConnector(fetcher=fetcher, sleeper=lambda _seconds: None)
    first = run_source(system, "divar", connector_factory=lambda: connector)
    assert first.created == 1

    fetcher.detail_post = {
        **RENT_POST,
        "seo": {
            "webInfo": {
                "title": "سویت ۵۰متری",
                "category_slug_persian": "اجاره کوتاه مدت",
            },
            "breadcrumbs": [
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "short-term-accommodation-rent"}}
                        }
                    }
                }
            ],
        },
    }
    second = run_source(system, "divar", connector_factory=lambda: connector)
    system.flush()

    listing = system.scalars(select(SourceListing).where(SourceListing.source == "divar")).one()
    assert second.seen == 1
    assert second.marked_gone == 1
    assert listing.is_gone is True
    assert listing.gone_at is not None
    assert listing.deal_type == "rent"  # last valid extraction remains auditable

    fetcher.detail_post = RENT_POST
    restored = run_source(system, "divar", connector_factory=lambda: connector)
    system.refresh(listing)
    assert restored.restored == 1
    assert listing.is_gone is False and listing.gone_at is None
