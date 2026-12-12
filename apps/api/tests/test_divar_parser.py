"""Offline tests for the Divar parser using synthetic pages modeled on real samples."""

from __future__ import annotations

from pathlib import Path

import json
from typing import Any

import pytest

from app.domain.listing_urls import external_id_from_url
from app.ingest.contracts import FetchDegraded, OutOfScopeListing
from app.ingest.divar import (
    BASE_URL,
    external_id_from_path,
    jalali_posted_to_iso,
    parse_category_html,
    parse_detail_html,
    parse_detail_observation,
)


def _detail_html(post: dict[str, Any]) -> str:
    state = {"currentPost": {"post": post}}
    body = json.dumps(state, ensure_ascii=False)
    return (
        "<html><head>"
        f"<script>window.__PRELOADED_STATE__ = {body};</script>"
        "</head><body><article></article></body></html>"
    )


def _base_post(**overrides: Any) -> dict[str, Any]:
    post: dict[str, Any] = {
        "token": "waHEj2FR",
        "city": {"id": "3", "slug": "mashhad", "name": "مشهد"},
        "seo": {
            "webInfo": {
                "title": "کوثر جنوبی تخلیه ۱۲۳متر فول نورگیر عالی خوش نقشه",
                "district_persian": "چهارچشمه",
                "city_persian": "مشهد",
                "category_slug_persian": "اجارهٔ آپارتمان",
            },
            "breadcrumbs": [
                {"searchData": {"formData": {"category": {"str": {"value": "real-estate"}}}}},
                {"searchData": {"formData": {"category": {"str": {"value": "residential-rent"}}}}},
                {"searchData": {"formData": {"category": {"str": {"value": "apartment-rent"}}}}},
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
                                    "data": {
                                        "text": "انتشار آگهی: ۴ آذر ۱۴۰۵، ۲۲:۳۷\n"
                                        "آخرین به‌روز‌رسانی: ۶ آذر ۱۴۰۵، ۱۳:۱۲"
                                    },
                                }
                            ],
                            "title": "پریروز در مشهد، چهارچشمه",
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
                                {"title": "متراژ", "value": "۱۲۳"},
                                {"title": "ساخت", "value": "۱۳۹۵"},
                                {"title": "اتاق", "value": "۲"},
                            ]
                        },
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "ودیعه", "value": "‏۳۰۰,۰۰۰,۰۰۰ تومان"},
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "اجارهٔ ماهانه", "value": "‏۴۵,۰۰۰,۰۰۰ تومان"},
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "ودیعه و اجاره", "value": "غیر قابل تبدیل"},
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "طبقه", "value": "۳"},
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
                                {"title": "روف گاردن", "available": False},
                            ]
                        },
                    },
                },
            ],
        },
    }
    post.update(overrides)
    return post


def test_rent_detail_maps_state_widgets_to_raw_listing():
    url = "https://divar.ir/v/کوثر-جنوبی-تخلیه/waHEj2FR"
    raw = parse_detail_html(_detail_html(_base_post()), url)

    assert raw is not None
    assert raw["external_id"] == "waHEj2FR"
    assert raw["title"] == "کوثر جنوبی تخلیه ۱۲۳متر فول نورگیر عالی خوش نقشه"
    assert raw["deal_type"] == "rent"
    assert raw["property_types"] == ["apartment"]
    assert raw["city_name"] == "مشهد"
    assert raw["district"] == "چهارچشمه"
    assert raw["built_area_m2"] == 123
    assert raw["land_area_m2"] is None
    assert raw["build_year"] == 1395
    assert raw["rooms"] == 2
    assert raw["floor"] == 3
    assert raw["total_floors"] is None
    assert raw["deposit"] == 300_000_000
    assert raw["monthly_rent"] == 45_000_000
    assert raw["price_status"] == "numeric"
    assert raw["price_note"] == "ودیعه و اجاره غیر قابل تبدیل"
    assert raw["posted_at"] == "2026-11-25"
    assert sorted(raw["amenities"]) == ["elevator", "parking", "storage"]
    assert raw["seller_type"] == "unknown"
    assert "املاک خانی" not in json.dumps(raw, ensure_ascii=False)  # no page text stored
    evidence_fields = {row["field_name"] for row in raw["field_evidence"]}
    assert {"deposit", "monthly_rent", "floor", "posted_at", "seller_type"} <= evidence_fields


def test_sale_land_detail_maps_prices_floor_range_and_subtype():
    post = _base_post(
        token="waBk7Riw",
        seo={
            "webInfo": {
                "title": "۲۰۰۰ متر زمین صنعتی",
                "district_persian": "احمدآباد",
                "city_persian": "مشهد",
                "category_slug_persian": "فروش دفتر صنعتی، کشاورزی، تجاری",
            },
            "breadcrumbs": [
                {"searchData": {"formData": {"category": {"str": {"value": "real-estate"}}}}},
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "industry-agriculture-business-sell"}}
                        }
                    }
                },
            ],
        },
        sections={
            "LIST_DATA": [
                {
                    "widgetType": "GROUP_INFO_ROW",
                    "dto": {
                        "widget_type": "GROUP_INFO_ROW",
                        "data": {
                            "items": [
                                {"title": "متراژ زمین", "value": "۲۰۴۸"},
                                {"title": "اتاق", "value": "بدون اتاق"},
                            ]
                        },
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "قیمت کل", "value": "‏۸,۱۹۲,۰۰۰,۰۰۰ تومان"},
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "قیمت هر متر", "value": "‏۴,۰۰۰,۰۰۰ تومان"},
                    },
                },
                {
                    "widgetType": "SELECTOR_ROW",
                    "dto": {
                        "widget_type": "SELECTOR_ROW",
                        "data": {
                            "modal_page": {
                                "widget_list": [
                                    {
                                        "widget_type": "UNEXPANDABLE_ROW",
                                        "data": {"title": "نوع ملک", "value": "زمین صنعتی"},
                                    }
                                ]
                            }
                        },
                    },
                },
            ]
        },
    )
    url = "https://divar.ir/v/۲۰۰۰-متر-زمین-صنعتی/waBk7Riw"
    raw = parse_detail_html(_detail_html(post), url)

    assert raw is not None
    assert raw["deal_type"] == "sale"
    assert raw["property_types"] == ["industrial"]
    assert raw["land_area_m2"] == 2048
    assert raw["built_area_m2"] is None
    assert raw["rooms"] == 0
    assert raw["price_total"] == 8_192_000_000
    assert raw["price_per_m2"] == 4_000_000
    assert raw["deposit"] is None and raw["monthly_rent"] is None


def test_floor_range_and_negotiable_price_are_parsed():
    post = _base_post(
        sections={
            "LIST_DATA": [
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "طبقه", "value": "۶ از ۶"},
                    },
                },
                {
                    "widgetType": "UNEXPANDABLE_ROW",
                    "dto": {
                        "widget_type": "UNEXPANDABLE_ROW",
                        "data": {"title": "قیمت کل", "value": "توافقی"},
                    },
                },
            ]
        }
    )
    raw = parse_detail_html(_detail_html(post), "https://divar.ir/v/واحد-125-متری/gacLm2PC")

    assert raw is not None
    assert raw["floor"] == 6
    assert raw["total_floors"] == 6
    assert raw["price_status"] == "negotiable"
    assert raw["price_total"] is None


def test_agency_seller_card_is_page_evidence():
    post = _base_post(
        sections={
            **_base_post()["sections"],
            "ESTATE": [
                {
                    "widgetType": "INFO_ROW",
                    "dto": {
                        "widget_type": "INFO_ROW",
                        "data": {
                            "subtitle": "مشاور املاک | فعالیت از آبان ۱۴۰۵",
                            "title": "گروه ساختمانی آلاچیق",
                        },
                    },
                }
            ],
        }
    )
    raw = parse_detail_html(
        _detail_html(post), "https://divar.ir/v/رهن-اجاره-آپارتمان-۷۵متری/waFMLZQG"
    )

    assert raw is not None
    assert raw["seller_type"] == "agency"
    # The agency display name alone is not stored as the owner's name.
    assert raw["owner_name"] is None



def test_seller_activity_date_alone_does_not_imply_agency():
    post = _base_post(
        sections={
            **_base_post()["sections"],
            "ESTATE": [
                {
                    "widgetType": "INFO_ROW",
                    "dto": {
                        "widget_type": "INFO_ROW",
                        "data": {
                            "subtitle": "فعالیت از آبان ۱۴۰۵",
                            "title": "کاربر دیوار",
                        },
                    },
                }
            ],
        }
    )
    raw = parse_detail_html(
        _detail_html(post), "https://divar.ir/v/واحد-75-متری/waFMLZQG"
    )

    assert raw is not None
    assert raw["seller_type"] == "unknown"


def test_short_term_category_is_explicitly_out_of_scope():
    post = _base_post(
        token="waJktMtF",
        seo={
            "webInfo": {
                "title": "سویت ۵۰متری",
                "district_persian": "غفوری",
                "city_persian": "مشهد",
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
    )
    observation = parse_detail_observation(
        _detail_html(post), "https://divar.ir/v/سویت-۵۰متری/waJktMtF"
    )

    assert isinstance(observation, OutOfScopeListing)
    assert observation.reason == "short_term_rental"
    assert observation.external_id == "waJktMtF"


def test_non_mashhad_city_is_explicitly_out_of_scope():
    post = _base_post(city={"id": "1", "slug": "tehran", "name": "تهران"})
    observation = parse_detail_observation(
        _detail_html(post), "https://divar.ir/v/آپارتمان-تهران/waXyz123"
    )

    assert isinstance(observation, OutOfScopeListing)
    assert observation.reason == "out_of_scope_city"


def test_unparseable_or_missing_state_returns_none():
    garbage_url = "https://divar.ir/v/x/waXY0001"
    assert parse_detail_html("<html><body>ناموجود</body></html>", garbage_url) is None
    post_without_token = _base_post()
    post_without_token.pop("token")
    assert (
        parse_detail_html(
            _detail_html(post_without_token), "https://divar.ir/s/mashhad/real-estate"
        )
        is None
    )


def test_category_page_discovery_from_json_ld():
    items = [
        {"url": "https://divar.ir/v/رهن-اپرتمان/ga0vWS6A", "@type": "Apartment"},
        {"url": "https://divar.ir/v/اپارتمان-رهن-واجاره/ga6rfeT9", "@type": "House"},
        {"url": "https://divar.ir/v/سویت-۵۰متری/waJktMtF", "@type": "CampingPitch"},
        {"url": "https://example.com/other", "@type": "Product"},
    ]
    html = (
        '<html><head><script type="application/ld+json">'
        + json.dumps(items, ensure_ascii=False)
        + "</script></head></html>"
    )
    links = parse_category_html(html, BASE_URL)

    assert [link["external_id"] for link in links] == ["ga0vWS6A", "ga6rfeT9", "waJktMtF"]
    # Parser ids and add-from-link ids must stay identical for the same real URLs.
    for link in links:
        assert link["external_id"] == external_id_from_url("divar", link["url"])


def test_external_id_from_path_matches_listing_urls_module():
    assert external_id_from_path("/v/رهن-اجاره-آپارتمان-۷۵متری/waFMLZQG") == "waFMLZQG"
    assert external_id_from_path("/v/واحد-125-متری-سه-خواب-سند-آماده/gacLm2PC") == "gacLm2PC"
    assert external_id_from_path("/s/mashhad/real-estate") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("انتشار آگهی: ۴ آذر ۱۴۰۵، ۲۲:۳۷", "2026-11-25"),
        ("انتشار آگهی: ۳۰ آبان ۱۴۰۵، ۱۹:۰۲", "2026-11-21"),
        ("انتشار آگهی: ۱ فروردین ۱۴۰۰، ۱۰:۰۰", "2021-03-21"),
        ("انتشار آگهی: ۱۱ دی ۱۳۷۵، ۰۸:۰۰", "1996-12-31"),
        ("بدون تاریخ", None),
    ],
)
def test_jalali_posted_dates_convert_to_iso(text: str, expected: str | None):
    assert jalali_posted_to_iso(text) == expected


@pytest.mark.parametrize(
    "title",
    [
        "سوییت آپارتمان تمیز با وسایل آشپزی",
        "سوئیت آپارتمان نزدیک حرم",
        "سویت ۵۰ متری",
        "Suite apartment",
    ],
)
def test_suite_title_is_out_of_scope_even_under_residential_rent(title: str):
    post = _base_post(
        seo={
            "webInfo": {
                "title": title,
                "district_persian": "مشهد",
                "city_persian": "مشهد",
                "category_slug_persian": "اجاره آپارتمان",
            },
            "breadcrumbs": [
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "residential-rent"}}
                        }
                    }
                }
            ],
        }
    )

    observation = parse_detail_observation(
        _detail_html(post), "https://divar.ir/v/suite/waJktMtF"
    )

    assert isinstance(observation, OutOfScopeListing)
    assert observation.reason == "short_term_rental"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("آپارتمان فروشی 75 با آسانسور", "apartment"),
        ("اپارتمان 85 متر در ولایت 1", "apartment"),
        ("ویلای مستقل", "villa"),
        ("مغازه تجاری", "shop"),
        ("زمین صنعتی", "industrial"),
    ],
)
def test_generic_residential_category_uses_explicit_title_property_type(
    title: str, expected: str
):
    post = _base_post(
        seo={
            "webInfo": {
                "title": title,
                "district_persian": "مشهد",
                "city_persian": "مشهد",
                "category_slug_persian": "فروش ملک",
            },
            "breadcrumbs": [
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "residential-sell"}}
                        }
                    }
                }
            ],
        }
    )

    raw = parse_detail_html(
        _detail_html(post), "https://divar.ir/v/property/waHEj2FR"
    )

    assert raw is not None
    assert raw["property_types"] == [expected]


def test_listing_without_title_is_not_imported():
    post = _base_post(
        seo={
            "webInfo": {
                "title": "   ",
                "district_persian": "مشهد",
                "city_persian": "مشهد",
                "category_slug_persian": "فروش آپارتمان",
            },
            "breadcrumbs": [
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "apartment-sell"}}
                        }
                    }
                }
            ],
        }
    )

    observation = parse_detail_observation(
        _detail_html(post), "https://divar.ir/v/property/waHEj2FR"
    )

    assert observation is None


def test_storage_amenity_does_not_overwrite_listing_title_or_property_type():
    post = _base_post(
        seo={
            "webInfo": {
                "title": "آپارتمان فروشی ۷۵ متری",
                "district_persian": "مشهد",
                "city_persian": "مشهد",
                "category_slug_persian": "فروش ملک",
            },
            "breadcrumbs": [
                {
                    "searchData": {
                        "formData": {
                            "category": {"str": {"value": "residential-sell"}}
                        }
                    }
                }
            ],
        },
        sections={
            "LIST_DATA": [
                {
                    "widgetType": "FEATURE_ROW",
                    "dto": {
                        "widget_type": "FEATURE_ROW",
                        "data": {"title": "انباری"},
                    },
                }
            ]
        },
    )

    raw = parse_detail_html(
        _detail_html(post), "https://divar.ir/v/property/waHEj2FR"
    )

    assert raw is not None
    assert raw["title"] == "آپارتمان فروشی ۷۵ متری"
    assert raw["property_types"] == ["apartment"]
    assert "storage" in raw["amenities"]


def test_empty_shell_page_is_fetch_degraded_not_removed():
    """A detail page served as an empty anti-bot shell (token=='', no city,
    no sections) must be reported as FetchDegraded so the next ingestion
    cycle retries it -- never silently dropped as None, never recorded as
    a confirmed removal/out-of-scope listing."""
    html = (Path(__file__).parent / "fixtures" / "ingestion" / "divar_empty_shell.html").read_text(
        encoding="utf-8"
    )
    result = parse_detail_observation(
        html, "https://divar.ir/v/رهن-و-اجاره-آپاتمان-طبقه-۳/wadQJaoM"
    )
    assert isinstance(result, FetchDegraded)
    assert result.source == "divar"
    assert result.external_id == "wadQJaoM"
