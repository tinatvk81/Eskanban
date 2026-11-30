import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import InvalidInput, ListingNotFound
from app.db.models import ListingInbox, SourceListing
from app.domain import sources as source_registry
from app.domain.listing_urls import external_id_from_url
from app.services.auth import AuthContext
from app.services.properties import create_property


def add_from_link(
    session: Session, actor: AuthContext, data: dict[str, Any]
) -> tuple[ListingInbox, SourceListing]:
    url = data["url"].strip()
    key = source_registry.detect_from_url(url)
    if key is None:
        raise InvalidInput("could not recognize the source from this link")

    # The id the connector uses (Sheypoor: numeric ad id), or a short hash. Never the whole
    # URL: external_id is String(120) and a Persian slug makes links much longer than that.
    external_id = external_id_from_url(key, url)
    listing = session.scalar(
        select(SourceListing).where(
            SourceListing.source == key, SourceListing.external_id == external_id
        )
    )
    if listing is None:
        listing = SourceListing(source=key, external_id=external_id, url=url)
        session.add(listing)

    for field in (
        "title",
        "owner_name",
        "owner_phone",
        "address",
        "city_id",
        "district",
        "deal_type",
        "property_types",
        "price_total",
        "deposit",
        "monthly_rent",
    ):
        value = data.get(field)
        if value:
            setattr(listing, field, value)
    session.flush()

    inbox = session.scalar(select(ListingInbox).where(ListingInbox.source_listing_id == listing.id))
    if inbox is None:
        inbox = ListingInbox(source_listing_id=listing.id, status="new")
        session.add(inbox)
        session.flush()
    return inbox, listing


def list_listings(session: Session, status: str | None, page: int, page_size: int):
    stmt = select(ListingInbox, SourceListing).join(
        SourceListing, SourceListing.id == ListingInbox.source_listing_id
    )
    if status:
        stmt = stmt.where(ListingInbox.status == status)

    count_stmt = (
        select(func.count())
        .select_from(ListingInbox)
        .join(SourceListing, SourceListing.id == ListingInbox.source_listing_id)
    )
    if status:
        count_stmt = count_stmt.where(ListingInbox.status == status)
    total = session.scalar(count_stmt)

    rows = session.execute(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return rows, total


def _get_inbox(session: Session, listing_inbox_id: uuid.UUID) -> ListingInbox:
    inbox = session.get(ListingInbox, listing_inbox_id)
    if inbox is None:
        raise ListingNotFound("listing not found")
    return inbox


def dismiss_listing(
    session: Session, listing_inbox_id: uuid.UUID
) -> tuple[ListingInbox, SourceListing]:
    inbox = _get_inbox(session, listing_inbox_id)
    inbox.status = "dismissed"
    session.flush()
    listing = session.get(SourceListing, inbox.source_listing_id)
    return inbox, listing


def convert_listing(
    session, actor: AuthContext, listing_inbox_id: uuid.UUID, property_values: dict[str, Any]
):
    inbox = _get_inbox(session, listing_inbox_id)
    listing = session.get(SourceListing, inbox.source_listing_id)

    # Prefill every source-derived Property field. The request contains only fields
    # explicitly supplied by the advisor; Pydantic defaults must not overwrite source data.
    source_fields = (
        "owner_name",
        "owner_phone",
        "address",
        "location_url",
        "city_id",
        "district",
        "deal_type",
        "property_types",
        "land_area_m2",
        "built_area_m2",
        "rooms",
        "floor",
        "total_floors",
        "total_units",
        "build_year",
        "direction",
        "is_corner",
        "amenities",
        "custom_amenities",
        "document_type",
        "document_note",
        "ownership_dang",
        "is_divided",
        "deed_scope",
        "ownership_kind",
        "occupancy",
        "vacate_date",
        "price_total",
        "price_per_m2",
        "deposit",
        "monthly_rent",
        "convertible_options",
        "price_note",
        "contract_end_date",
        "delivery_date",
        "payment_terms",
    )
    values = {
        name: getattr(listing, name) for name in source_fields if getattr(listing, name) is not None
    }
    values.update(property_values)

    prop = create_property(session, actor, values)
    prop.source = listing.source
    prop.source_url = listing.url

    inbox.status = "converted"
    inbox.converted_property_id = prop.id
    session.flush()
    return prop


def list_collected_listings(
    session: Session,
    source: str | None,
    page: int,
    page_size: int,
    seller_type: str | None = None,
    posted_after: date | None = None,
    city_id: int | None = None,
    deal_type: str | None = None,
    property_type: str | None = None,
):
    """List globally collected ads with composable filters.

    The collected listings are global. Inbox state is tenant-scoped
    through the current session and the outer join.
    """
    stmt = (
        select(SourceListing, ListingInbox)
        .outerjoin(
            ListingInbox,
            ListingInbox.source_listing_id == SourceListing.id,
        )
    )
    count_stmt = select(func.count()).select_from(SourceListing)

    predicates = []

    if source:
        predicates.append(SourceListing.source == source)

    if seller_type:
        predicates.append(SourceListing.seller_type == seller_type)

    if posted_after:
        predicates.append(SourceListing.posted_at >= posted_after)

    if city_id is not None:
        predicates.append(SourceListing.city_id == city_id)

    if deal_type:
        predicates.append(SourceListing.deal_type == deal_type)

    if property_type:
        predicates.append(
            SourceListing.property_types.contains([property_type])
        )

    if predicates:
        stmt = stmt.where(*predicates)
        count_stmt = count_stmt.where(*predicates)

    total = session.scalar(count_stmt) or 0

    rows = session.execute(
        stmt.order_by(
            SourceListing.last_seen_at.desc(),
            SourceListing.id,
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return rows, total


def adopt_collected_listing(
    session: Session, source_listing_id: uuid.UUID
) -> tuple[ListingInbox, SourceListing]:
    """Add a global source listing to the current agency inbox, only once."""
    listing = session.get(SourceListing, source_listing_id)
    if listing is None:
        raise ListingNotFound("listing not found")

    inbox = session.scalar(
        select(ListingInbox).where(
            ListingInbox.source_listing_id == source_listing_id
        )
    )
    if inbox is None:
        inbox = ListingInbox(source_listing_id=source_listing_id, status="new")
        session.add(inbox)
        session.flush()

    return inbox, listing

