from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.db.models import (
    ListingInbox,
    Plan,
    Property,
    Role,
    SourceListing,
    SourceListingFieldEvidence,
)
from app.db.session import tenant_session
from app.ingest.contracts import OutOfScopeListing
from app.ingest.mapper import map_raw_listing
from app.ingest.service import ingest_listings, purge_expired_gone_listings
from app.services import properties as property_service
from tests.conftest import make_ctx, prop_values

T1 = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
T2 = T1 + timedelta(days=1)


def _raw(external_id: str = "lifecycle-1") -> dict[str, object]:
    return {
        "external_id": external_id,
        "url": f"https://www.sheypoor.com/v/{external_id}",
        "title": "آپارتمان نمونه",
        "deal_type": "sale",
        "property_types": ["apartment"],
        "price_total": 5_000_000_000,
    }


def _count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_explicit_out_of_scope_observation_marks_only_existing_listing_gone(
    ingestion_clean, system
):
    item = map_raw_listing("sheypoor", _raw())
    other_source_raw = _raw() | {"url": "https://divar.ir/v/lifecycle-1"}
    other_source_item = map_raw_listing("divar", other_source_raw)
    ingest_listings(system, [item, other_source_item], now=T1)
    listing = system.scalars(
        select(SourceListing).where(SourceListing.source == "sheypoor")
    ).one()
    listing_id = listing.id

    observation = OutOfScopeListing(
        source="sheypoor",
        external_id="lifecycle-1",
        url="https://www.sheypoor.com/v/lifecycle-1",
        reason="short_term_rental",
    )
    result = ingest_listings(system, [], out_of_scope=[observation], now=T2)

    assert result.seen == 1
    assert result.marked_gone == 1
    system.refresh(listing)
    assert listing.id == listing_id
    assert listing.is_gone is True
    assert listing.gone_at == T2
    other_source = system.scalars(
        select(SourceListing).where(SourceListing.source == "divar")
    ).one()
    assert other_source.is_gone is False

    repeated = ingest_listings(
        system, [], out_of_scope=[observation], now=T2 + timedelta(days=1)
    )
    assert repeated.marked_gone == 0
    system.refresh(listing)
    assert listing.gone_at == T2


def test_in_scope_observation_wins_over_duplicate_out_of_scope_signal(
    ingestion_clean, system
):
    item = map_raw_listing("sheypoor", _raw())
    observation = OutOfScopeListing(
        source="sheypoor",
        external_id="lifecycle-1",
        url="https://www.sheypoor.com/v/lifecycle-1",
        reason="short_term_rental",
    )
    result = ingest_listings(system, [item], out_of_scope=[observation], now=T1)

    assert result.created == 1
    assert result.marked_gone == 0
    listing = system.scalars(select(SourceListing)).one()
    assert listing.is_gone is False and listing.gone_at is None


def test_90_day_purge_cascades_inbox_and_evidence_but_preserves_property(
    ingestion_clean, system, db, make_agency, city_ids
):
    agency = make_agency("gone-retention", plan=Plan.SMALL, seats=3)
    manager = make_ctx(agency["agency_id"], agency["manager_id"], Role.MANAGER)
    with tenant_session(agency["agency_id"], engine=db) as tenant:
        prop = property_service.create_property(
            tenant, manager, prop_values(city_ids["mashhad"])
        )
        property_id = prop.id
        tenant.commit()

    item = map_raw_listing("sheypoor", _raw("purge-1"))
    ingest_listings(system, [item], now=T1)
    listing = system.scalars(select(SourceListing)).one()
    system.add(
        ListingInbox(
            agency_id=agency["agency_id"],
            source_listing_id=listing.id,
            status="converted",
            converted_property_id=property_id,
            assigned_user_id=agency["manager_id"],
        )
    )
    system.add(
        SourceListingFieldEvidence(
            source_listing_id=listing.id,
            field_name="title",
            observed_value="آپارتمان نمونه",
            source_section="title",
            extraction_method="structured_data",
            confidence=0.99,
        )
    )
    listing.is_gone = True
    listing.gone_at = T2
    system.flush()

    before_expiry = T2 + timedelta(days=89, hours=23, minutes=59)
    assert purge_expired_gone_listings(system, now=before_expiry) == 0
    assert _count(system, SourceListing) == 1

    at_expiry = T2 + timedelta(days=90)
    assert purge_expired_gone_listings(system, now=at_expiry) == 1
    system.flush()

    assert _count(system, SourceListing) == 0
    assert _count(system, ListingInbox) == 0
    assert _count(system, SourceListingFieldEvidence) == 0
    assert system.get(Property, property_id) is not None


def test_purge_ignores_active_or_gone_without_timestamp(ingestion_clean, system):
    active = map_raw_listing("sheypoor", _raw("active-1"))
    unknown_gone_date = map_raw_listing("sheypoor", _raw("gone-no-date"))
    ingest_listings(system, [active, unknown_gone_date], now=T1)
    rows = system.scalars(select(SourceListing).order_by(SourceListing.external_id)).all()
    rows[0].gone_at = T1 - timedelta(days=365)  # active rows are never purged
    rows[1].is_gone = True
    rows[1].gone_at = None  # missing timestamp is not enough for retention
    system.flush()

    assert purge_expired_gone_listings(system, now=T1 + timedelta(days=365)) == 0
    assert _count(system, SourceListing) == 2


def test_purge_rejects_non_positive_retention(system):
    import pytest

    with pytest.raises(ValueError, match="at least 1"):
        purge_expired_gone_listings(system, retention_days=0)


def test_new_out_of_scope_identity_does_not_create_a_source_listing(
    ingestion_clean, system
):
    observation = OutOfScopeListing(
        source="sheypoor",
        external_id="never-seen-before",
        url="https://www.sheypoor.com/v/never-seen-before",
        reason="short_term_rental",
    )
    result = ingest_listings(system, [], out_of_scope=[observation], now=T2)
    assert result.seen == 1 and result.marked_gone == 0
    assert _count(system, SourceListing) == 0
