import uuid
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import Forbidden, InvalidInput, ListingNotFound, UserNotFound
from app.db.models import ListingInbox, ListingInboxEvent, Role, SourceListing, User
from app.domain import sources as source_registry
from app.domain.listing_urls import external_id_from_url
from app.services.auth import AuthContext
from app.services.properties import create_property


def _require_listing_access(inbox: ListingInbox, actor: AuthContext) -> None:
    if actor.role is not Role.MANAGER and inbox.assigned_user_id != actor.user_id:
        # Deliberately indistinguishable from a missing/foreign-tenant inbox row.
        raise ListingNotFound("listing not found")


def _get_inbox(
    session: Session, listing_inbox_id: uuid.UUID, actor: AuthContext | None = None
) -> ListingInbox:
    inbox = session.get(ListingInbox, listing_inbox_id)
    if inbox is None:
        raise ListingNotFound("listing not found")
    if actor is not None:
        _require_listing_access(inbox, actor)
    return inbox


def _record_event(
    session: Session,
    actor: AuthContext,
    inbox: ListingInbox,
    *,
    event_type: str,
    reason: str | None = None,
    previous_assigned_user_id: uuid.UUID | None = None,
    assigned_user_id: uuid.UUID | None = None,
) -> ListingInboxEvent:
    event = ListingInboxEvent(
        agency_id=actor.agency_id,
        listing_inbox_id=inbox.id,
        event_type=event_type,
        actor_user_id=actor.user_id,
        previous_assigned_user_id=previous_assigned_user_id,
        assigned_user_id=assigned_user_id,
        reason=reason,
    )
    session.add(event)
    session.flush()
    return event


def _validate_assignee(session: Session, user_id: uuid.UUID) -> User:
    user = session.get(User, user_id)
    if user is None or not user.is_active:
        raise UserNotFound("user not found")
    return user


def add_from_link(
    session: Session, actor: AuthContext, data: dict[str, Any]
) -> tuple[ListingInbox, SourceListing]:
    url = data["url"].strip()
    key = source_registry.detect_from_url(url)
    if key is None:
        raise InvalidInput("could not recognize the source from this link")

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
        "title", "owner_name", "owner_phone", "address", "city_id", "district",
        "deal_type", "property_types", "price_total", "deposit", "monthly_rent",
    ):
        value = data.get(field)
        if value:
            setattr(listing, field, value)
    session.flush()

    inbox = session.scalar(
        select(ListingInbox).where(ListingInbox.source_listing_id == listing.id)
    )
    if inbox is None:
        inbox = ListingInbox(
            source_listing_id=listing.id,
            status="new",
            assigned_user_id=actor.user_id,
        )
        session.add(inbox)
        session.flush()
    # Re-adding an existing ad must never silently steal its current assignment.
    _require_listing_access(inbox, actor)
    return inbox, listing


def list_listings(
    session: Session,
    actor: AuthContext,
    status: str | None,
    page: int,
    page_size: int,
    assigned_user_id: uuid.UUID | None = None,
):
    stmt = select(ListingInbox, SourceListing).join(
        SourceListing, SourceListing.id == ListingInbox.source_listing_id
    )
    count_stmt = (
        select(func.count())
        .select_from(ListingInbox)
        .join(SourceListing, SourceListing.id == ListingInbox.source_listing_id)
    )
    if actor.role is not Role.MANAGER:
        stmt = stmt.where(ListingInbox.assigned_user_id == actor.user_id)
        count_stmt = count_stmt.where(ListingInbox.assigned_user_id == actor.user_id)
    elif assigned_user_id is not None:
        stmt = stmt.where(ListingInbox.assigned_user_id == assigned_user_id)
        count_stmt = count_stmt.where(ListingInbox.assigned_user_id == assigned_user_id)
    if status:
        stmt = stmt.where(ListingInbox.status == status)
        count_stmt = count_stmt.where(ListingInbox.status == status)
    total = session.scalar(count_stmt) or 0
    rows = session.execute(
        stmt.order_by(ListingInbox.created_at.desc(), ListingInbox.id)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return rows, total


def dismiss_listing(
    session: Session,
    actor: AuthContext,
    listing_inbox_id: uuid.UUID,
    reason: str,
) -> tuple[ListingInbox, SourceListing]:
    inbox = _get_inbox(session, listing_inbox_id, actor)
    if inbox.status != "new":
        raise InvalidInput("only a new listing can be rejected")
    cleaned_reason = reason.strip()
    if not cleaned_reason or len(cleaned_reason) > 1000:
        raise InvalidInput("rejection reason must be 1-1000 characters")
    inbox.status = "dismissed"
    _record_event(
        session,
        actor,
        inbox,
        event_type="rejected",
        reason=cleaned_reason,
        assigned_user_id=inbox.assigned_user_id,
    )
    session.flush()
    listing = session.get(SourceListing, inbox.source_listing_id)
    return inbox, listing


def reassign_listing(
    session: Session,
    actor: AuthContext,
    listing_inbox_id: uuid.UUID,
    new_assigned_user_id: uuid.UUID,
) -> tuple[ListingInbox, SourceListing]:
    if actor.role is not Role.MANAGER:
        raise Forbidden("only a manager can reassign listings")
    inbox = _get_inbox(session, listing_inbox_id, actor)
    if inbox.status == "converted":
        raise InvalidInput("a converted listing cannot be reassigned")
    assignee = _validate_assignee(session, new_assigned_user_id)
    if assignee.agency_id != actor.agency_id:
        raise UserNotFound("user not found")
    if inbox.assigned_user_id != assignee.id:
        previous_id = inbox.assigned_user_id
        inbox.assigned_user_id = assignee.id
        # A new owner receives a fresh work item; the rejection event remains immutable.
        if inbox.status == "dismissed":
            inbox.status = "new"
        _record_event(
            session,
            actor,
            inbox,
            event_type="assigned",
            previous_assigned_user_id=previous_id,
            assigned_user_id=assignee.id,
        )
        session.flush()
    listing = session.get(SourceListing, inbox.source_listing_id)
    return inbox, listing


def list_listing_history(
    session: Session, actor: AuthContext, listing_inbox_id: uuid.UUID
):
    inbox = _get_inbox(session, listing_inbox_id, actor)
    actor_user = aliased(User, name="actor_user")
    previous_user = aliased(User, name="previous_user")
    assigned_user = aliased(User, name="assigned_user")
    stmt = (
        select(ListingInboxEvent, actor_user, previous_user, assigned_user)
        .join(actor_user, actor_user.id == ListingInboxEvent.actor_user_id)
        .outerjoin(previous_user, previous_user.id == ListingInboxEvent.previous_assigned_user_id)
        .outerjoin(assigned_user, assigned_user.id == ListingInboxEvent.assigned_user_id)
        .where(ListingInboxEvent.listing_inbox_id == inbox.id)
        .order_by(ListingInboxEvent.created_at.asc(), ListingInboxEvent.id.asc())
    )
    return session.execute(stmt).all()


def convert_listing(
    session, actor: AuthContext, listing_inbox_id: uuid.UUID, property_values: dict[str, Any]
):
    inbox = _get_inbox(session, listing_inbox_id, actor)
    if inbox.status != "new":
        raise InvalidInput("only a new listing can be converted")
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

    prop = create_property(
        session, actor, values, owner_user_id=inbox.assigned_user_id
    )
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
    session: Session, actor: AuthContext, source_listing_id: uuid.UUID
) -> tuple[ListingInbox, SourceListing]:
    """Adopt a global source listing into this agency, assigned to the adopter."""
    listing = session.get(SourceListing, source_listing_id)
    if listing is None:
        raise ListingNotFound("listing not found")

    inbox = session.scalar(
        select(ListingInbox).where(ListingInbox.source_listing_id == source_listing_id)
    )
    if inbox is None:
        inbox = ListingInbox(
            source_listing_id=source_listing_id,
            status="new",
            assigned_user_id=actor.user_id,
        )
        session.add(inbox)
        session.flush()
    else:
        _require_listing_access(inbox, actor)
    return inbox, listing

