from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from app.db.models import ListingInbox, SourceListing
from app.ingest.contracts import NormalizedListing
from app.ingest.service import UNMAPPED_FIELDS, ingest_listings

T1 = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
T2 = T1 + timedelta(days=1)


def _item(**overrides) -> NormalizedListing:
    base = {
        "source": "divar",
        "external_id": "a1",
        "url": "https://divar.ir/v/a1",
        "title": "Old title",
        "price_total": 1_000_000,
        "property_types": ("apartment",),
    }
    base.update(overrides)
    return NormalizedListing(**base)


def _count(session) -> int:
    return session.scalar(select(func.count()).select_from(SourceListing))


def _get(session, external_id="a1") -> SourceListing:
    session.expire_all()
    return session.scalars(
        select(SourceListing).where(SourceListing.external_id == external_id)
    ).one()


@pytest.fixture
def clean(db):
    def _truncate():
        with db.begin() as conn:
            conn.execute(text("TRUNCATE listing_inbox, source_listings CASCADE"))

    _truncate()
    yield
    _truncate()


def test_every_normalized_field_maps_to_a_column():
    assert UNMAPPED_FIELDS == ()


def test_creates_new_listing(clean, system):
    result = ingest_listings(system, [_item()], now=T1)
    assert (result.seen, result.created, result.updated, result.restored) == (1, 1, 0, 0)
    row = _get(system)
    assert row.first_seen_at == T1 and row.last_seen_at == T1
    assert row.is_gone is False and row.gone_at is None


def test_resolves_city_id_for_mashhad_city_name(clean, system, city_ids):
    """city_id is never supplied by a connector; it must be resolved here by
    an exact match on city_name, scoped to Mashhad for now."""
    ingest_listings(system, [_item(city_name="مشهد")], now=T1)
    row = _get(system)
    assert row.city_id == city_ids["mashhad"]


def test_does_not_guess_city_id_for_an_unmatched_city_name(clean, system, city_ids):
    """A city_name that is not an exact, known match (e.g. a non-Mashhad
    city that slipped through a connector with no scope guard) must never
    be assigned a city_id -- no fuzzy matching, no fallback city."""
    ingest_listings(system, [_item(city_name="اندیشه")], now=T1)
    row = _get(system)
    assert row.city_id is None


def test_city_id_self_heals_on_a_pre_existing_row(clean, system, city_ids):
    """A row ingested before this resolution existed (city_id left NULL)
    must pick up city_id on its next ordinary ingestion cycle, without a
    separate backfill, as long as it is seen again."""
    ingest_listings(system, [_item(city_name=None)], now=T1)
    assert _get(system).city_id is None

    ingest_listings(system, [_item(city_name="مشهد")], now=T2)
    assert _get(system).city_id == city_ids["mashhad"]


def test_updates_existing_listing_and_keeps_first_seen(clean, system):
    ingest_listings(system, [_item()], now=T1)
    result = ingest_listings(system, [_item(title="New title", price_total=2_000_000)], now=T2)
    assert (result.created, result.updated) == (0, 1)
    assert _count(system) == 1
    row = _get(system)
    assert row.title == "New title" and row.price_total == 2_000_000
    assert row.first_seen_at == T1 and row.last_seen_at == T2


def test_deduplicates_within_one_batch(clean, system):
    result = ingest_listings(system, [_item(), _item(title="Dup")], now=T1)
    assert (result.seen, result.created, result.updated) == (2, 1, 1)
    assert _count(system) == 1


def test_same_external_id_in_other_source_is_separate(clean, system):
    ingest_listings(system, [_item(), _item(source="sheypoor")], now=T1)
    assert _count(system) == 2


def test_gone_listing_is_restored_when_seen_again(clean, system):
    ingest_listings(system, [_item()], now=T1)
    row = _get(system)
    row.is_gone = True
    row.gone_at = T1
    system.flush()

    result = ingest_listings(system, [_item()], now=T2)
    assert (result.updated, result.restored) == (1, 1)
    row = _get(system)
    assert row.is_gone is False and row.gone_at is None and row.last_seen_at == T2


def test_ingestion_never_creates_inbox_rows(clean, system):
    ingest_listings(system, [_item(), _item(external_id="a2")], now=T1)
    assert system.scalar(select(func.count()).select_from(ListingInbox)) == 0


def test_unobserved_fields_keep_previous_values(clean, system):
    from app.ingest.mapper import map_raw_listing

    first = map_raw_listing(
        "divar",
        {
            "external_id": "partial-1",
            "url": "https://divar.ir/v/partial-1",
            "title": "عنوان قبلی",
            "price_total": 900_000,
        },
    )
    second = map_raw_listing(
        "divar",
        {
            "external_id": "partial-1",
            "url": "https://divar.ir/v/partial-1",
            "owner_name": "مالک جدید",
        },
    )
    ingest_listings(system, [first], now=T1)
    ingest_listings(system, [second], now=T2)
    row = _get(system, "partial-1")
    assert row.title == "عنوان قبلی"
    assert row.price_total == 900_000
    assert row.owner_name == "مالک جدید"


def test_explicitly_observed_empty_value_clears_previous_value(clean, system):
    from app.ingest.mapper import map_raw_listing

    first = map_raw_listing(
        "divar",
        {"external_id": "clear-1", "url": "https://divar.ir/v/clear-1", "owner_name": "مالک"},
    )
    second = map_raw_listing(
        "divar",
        {"external_id": "clear-1", "url": "https://divar.ir/v/clear-1", "owner_name": ""},
    )
    ingest_listings(system, [first], now=T1)
    ingest_listings(system, [second], now=T2)
    assert _get(system, "clear-1").owner_name is None


def test_field_evidence_is_saved_and_conflict_is_flagged(clean, system):
    from app.db.models import SourceListingFieldEvidence
    from app.ingest.mapper import map_raw_listing

    first = map_raw_listing(
        "sheypoor",
        {
            "external_id": "evidence-1",
            "url": "https://sheypoor.com/ad/1",
            "built_area_m2": 160,
            "field_evidence": [
                {
                    "field_name": "built_area_m2",
                    "value": 160,
                    "source_section": "specifications",
                    "extraction_method": "structured_data",
                    "confidence": 0.99,
                }
            ],
        },
    )
    second = map_raw_listing(
        "sheypoor",
        {
            "external_id": "evidence-1",
            "url": "https://sheypoor.com/ad/1",
            "built_area_m2": 170,
            "field_evidence": [
                {
                    "field_name": "built_area_m2",
                    "value": 170,
                    "source_section": "description",
                    "extraction_method": "semantic_parser",
                    "confidence": 0.91,
                }
            ],
        },
    )
    ingest_listings(system, [first], now=T1)
    ingest_listings(system, [second], now=T2)
    rows = system.scalars(
        select(SourceListingFieldEvidence).where(
            SourceListingFieldEvidence.field_name == "built_area_m2"
        )
    ).all()
    assert len(rows) == 2
    # SQL row order is unspecified; assert the conflict distribution, not position.
    assert sum(row.conflict_detected is False for row in rows) == 1
    assert sum(row.conflict_detected is True for row in rows) == 1
