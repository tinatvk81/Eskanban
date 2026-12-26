import uuid
from datetime import date
from typing import Any

from sqlalchemy import delete, exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.errors import (
    Forbidden,
    InvalidInput,
    ListingAlreadyAdded,
    ListingNotFound,
    MissingPropertyValues,
    UserNotFound,
)
from app.core.text import normalize_text
from app.db.models import (
    AgencyNeighborhoodExclusion,
    City,
    ListingInbox,
    ListingInboxEvent,
    ListingInboxPin,
    Neighborhood,
    NeighborhoodPreference,
    Property,
    Role,
    SourceListing,
    SourceListingNote,
    SourceListingPin,
    User,
    SourceListingHide,
)
from app.domain import sources as source_registry
from app.domain.listing_urls import external_id_from_url
from app.services.auth import AuthContext
from app.services.properties import create_property


def _normalized_district_expression(column):
    """Normalize district text consistently on both sides of SQL comparisons."""
    expression = func.lower(func.trim(column))
    expression = func.translate(
        expression,
        "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
        "01234567890123456789",
    )
    for old, new in (("\u200c", " "), ("ي", "ی"), ("ك", "ک")):
        expression = func.replace(expression, old, new)
    return func.regexp_replace(expression, r"\s+", " ", "g")



def _not_agency_excluded(actor: AuthContext):
    """SQL predicate: the source listing's neighborhood is not banned for the actor's agency.

    Uses the same district normalization as the preferences filter. A listing without a
    district never matches a ban, so it stays visible.
    """
    exclusion_district = _normalized_district_expression(AgencyNeighborhoodExclusion.district)
    source_district = _normalized_district_expression(SourceListing.district)
    return ~exists(
        select(1).where(
            AgencyNeighborhoodExclusion.agency_id == actor.agency_id,
            AgencyNeighborhoodExclusion.city_id == SourceListing.city_id,
            exclusion_district == source_district,
        )
    )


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
        # A banned neighborhood cannot enter this agency's Inbox through a pasted link.
        allowed = session.scalar(
            select(SourceListing.id).where(
                SourceListing.id == listing.id, _not_agency_excluded(actor)
            )
        )
        if allowed is None:
            raise InvalidInput("this neighborhood is blocked by your agency")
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
    source: str | None = None,
    query: str | None = None,
):
    stmt = select(ListingInbox, SourceListing).join(
        SourceListing, SourceListing.id == ListingInbox.source_listing_id
    )
    count_stmt = (
        select(func.count())
        .select_from(ListingInbox)
        .join(SourceListing, SourceListing.id == ListingInbox.source_listing_id)
    )
    # Agency neighborhood bans hide pending rows for every role. Rows already
    # converted into a Property file stay visible.
    visible = (ListingInbox.status == "converted") | _not_agency_excluded(actor)
    stmt = stmt.where(visible)
    count_stmt = count_stmt.where(visible)
    if actor.role is not Role.MANAGER:
        stmt = stmt.where(ListingInbox.assigned_user_id == actor.user_id)
        count_stmt = count_stmt.where(ListingInbox.assigned_user_id == actor.user_id)
    elif assigned_user_id is not None:
        stmt = stmt.where(ListingInbox.assigned_user_id == assigned_user_id)
        count_stmt = count_stmt.where(ListingInbox.assigned_user_id == assigned_user_id)
    if status:
        stmt = stmt.where(ListingInbox.status == status)
        count_stmt = count_stmt.where(ListingInbox.status == status)
    if source:
        stmt = stmt.where(SourceListing.source == source)
        count_stmt = count_stmt.where(SourceListing.source == source)
    if query:
        needle = f"%{query}%"
        matches = (
            SourceListing.title.ilike(needle)
            | SourceListing.owner_name.ilike(needle)
            | SourceListing.owner_phone.ilike(needle)
            | SourceListing.district.ilike(needle)
            | SourceListing.city_name.ilike(needle)
            | SourceListing.location_raw.ilike(needle)
        )
        stmt = stmt.where(matches)
        count_stmt = count_stmt.where(matches)
    pinned = (
        exists(
            select(1).where(
                ListingInboxPin.listing_inbox_id == ListingInbox.id,
                ListingInboxPin.user_id == actor.user_id,
            )
        )
        if actor.role is not Role.MANAGER
        else None
    )
    total = session.scalar(count_stmt) or 0
    ordering = [ListingInbox.created_at.desc(), ListingInbox.id]
    if pinned is not None:
        ordering.insert(0, pinned.desc())
    rows = session.execute(
        stmt.order_by(*ordering)
        .offset((page - 1) * page_size).limit(page_size)
    ).all()
    return rows, total


def set_listing_pin(
    session: Session, actor: AuthContext, listing_inbox_id: uuid.UUID, *, pinned: bool
) -> tuple[ListingInbox, SourceListing]:
    """Create/remove only the authenticated advisor's personal pin."""
    if actor.role is not Role.ADVISOR:
        raise Forbidden("only an advisor can pin their own listings")
    inbox = _get_inbox(session, listing_inbox_id, actor)
    if inbox.assigned_user_id != actor.user_id:
        raise ListingNotFound("listing not found")
    if inbox.status != "new":
        raise InvalidInput("only active listings can be pinned")
    existing = session.scalar(
        select(ListingInboxPin).where(
            ListingInboxPin.listing_inbox_id == inbox.id,
            ListingInboxPin.user_id == actor.user_id,
        )
    )
    if pinned and existing is None:
        session.add(
            ListingInboxPin(
                agency_id=actor.agency_id,
                listing_inbox_id=inbox.id,
                user_id=actor.user_id,
            )
        )
        session.flush()
    elif not pinned and existing is not None:
        session.delete(existing)
        session.flush()
    listing = session.get(SourceListing, inbox.source_listing_id)
    return inbox, listing


def list_pinned_inbox_ids(
    session: Session, actor: AuthContext, inbox_ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    if actor.role is not Role.ADVISOR or not inbox_ids:
        return set()
    return set(
        session.scalars(
            select(ListingInboxPin.listing_inbox_id).where(
                ListingInboxPin.user_id == actor.user_id,
                ListingInboxPin.listing_inbox_id.in_(inbox_ids),
            )
        ).all()
    )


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
    session.execute(
        delete(ListingInboxPin).where(ListingInboxPin.listing_inbox_id == inbox.id)
    )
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
        session.execute(
            delete(ListingInboxPin).where(ListingInboxPin.listing_inbox_id == inbox.id)
        )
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
    session.execute(
        delete(ListingInboxPin).where(ListingInboxPin.listing_inbox_id == inbox.id)
    )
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
    district: str | None = None,
    actor: AuthContext | None = None,
):
    """List globally collected ads with composable filters.

    The collected listings are global and returned once per SourceListing. The
    inbox join is constrained to the actor's own agency, so a foreign agency's
    inbox row can neither duplicate a listing nor leak its status/assignee.

    Exact duplicates (same owner phone, city, district, built area, and price)
    are collapsed to the earliest-seen copy; later copies are hidden entirely.
    """
    from sqlalchemy import and_, or_
    from sqlalchemy.orm import aliased

    Earlier = aliased(SourceListing)

    stmt = select(SourceListing, ListingInbox)
    if actor is not None:
        stmt = stmt.outerjoin(
            ListingInbox,
            (ListingInbox.source_listing_id == SourceListing.id)
            & (ListingInbox.agency_id == actor.agency_id),
        )
    count_stmt = select(func.count()).select_from(SourceListing)

    predicates = []

    price_match = or_(
        and_(Earlier.price_total.is_not(None), Earlier.price_total == SourceListing.price_total),
        and_(
            Earlier.deposit.is_not(None),
            Earlier.monthly_rent.is_not(None),
            Earlier.deposit == SourceListing.deposit,
            Earlier.monthly_rent == SourceListing.monthly_rent,
        ),
    )
    is_earlier_copy = or_(
        Earlier.first_seen_at < SourceListing.first_seen_at,
        and_(Earlier.first_seen_at == SourceListing.first_seen_at, Earlier.id < SourceListing.id),
    )
    has_earlier_duplicate = exists(
        select(1).where(
            Earlier.id != SourceListing.id,
            Earlier.owner_phone.is_not(None),
            Earlier.owner_phone == SourceListing.owner_phone,
            Earlier.city_id == SourceListing.city_id,
            _normalized_district_expression(Earlier.district)
            == _normalized_district_expression(SourceListing.district),
            Earlier.built_area_m2.is_not(None),
            Earlier.built_area_m2 == SourceListing.built_area_m2,
            price_match,
            is_earlier_copy,
        )
    )
    predicates.append(~has_earlier_duplicate)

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

    if district:
        if district == "__unknown__":
            predicates.append(SourceListing.district.is_(None))
        else:
            predicates.append(
                _normalized_district_expression(SourceListing.district)
                == _normalized_district_expression(district)
            )

    # Preferences belong to the authenticated user, not the agency as a whole.
    # An include rule is activated independently for each city.
    if actor is not None:
        district_expr = _normalized_district_expression(SourceListing.district)

        exclusion_district_expr = _normalized_district_expression(
            AgencyNeighborhoodExclusion.district
        )
        matches_agency_exclusion = exists(
            select(1).where(
                AgencyNeighborhoodExclusion.agency_id == actor.agency_id,
                AgencyNeighborhoodExclusion.city_id == SourceListing.city_id,
                exclusion_district_expr == district_expr,
            )
        )

        # Agency ban applies to every role in the agency, including Manager.
        predicates.append(~matches_agency_exclusion)

        preference_district_expr = _normalized_district_expression(NeighborhoodPreference.district)

        preference_base = (
            NeighborhoodPreference.agency_id == actor.agency_id,
            NeighborhoodPreference.user_id == actor.user_id,
            NeighborhoodPreference.city_id == SourceListing.city_id,
        )

        has_include_for_city = exists(
            select(1).where(
                *preference_base,
                NeighborhoodPreference.mode == "include",
            )
        )

        matches_include = exists(
            select(1).where(
                *preference_base,
                NeighborhoodPreference.mode == "include",
                preference_district_expr == district_expr,
            )
        )

        matches_exclude = exists(
            select(1).where(
                *preference_base,
                NeighborhoodPreference.mode == "exclude",
                preference_district_expr == district_expr,
            )
        )

        # Exclude wins. If the city has include rules, a listing must match one.
        predicates.append(
            ~matches_exclude & (~has_include_for_city | matches_include)
        )
        is_hidden_by_user = exists(
            select(1).where(
                SourceListingHide.source_listing_id == SourceListing.id,
                SourceListingHide.user_id == actor.user_id,
            )
        )
        predicates.append(~is_hidden_by_user)
        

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
    # An agency-banned neighborhood cannot be adopted by id either (no bypass).
    allowed = session.scalar(
        select(SourceListing.id).where(
            SourceListing.id == source_listing_id, _not_agency_excluded(actor)
        )
    )
    if allowed is None:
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



# File: apps/api/app/services/listings.py
# تابع جدید را بعد از adopt_collected_listing اضافه کن:

def hide_collected_listing(
    session: Session, actor: AuthContext, source_listing_id: uuid.UUID
) -> None:
    """Permanently remove a not-yet-adopted source listing from this user's own
    browse view. Idempotent. Does not affect other users or the global listing."""
    listing = session.get(SourceListing, source_listing_id)
    if listing is None:
        raise ListingNotFound("listing not found")

    existing = session.scalar(
        select(SourceListingHide).where(
            SourceListingHide.source_listing_id == source_listing_id,
            SourceListingHide.user_id == actor.user_id,
        )
    )
    if existing is None:
        session.add(
            SourceListingHide(
                agency_id=actor.agency_id,
                source_listing_id=source_listing_id,
                user_id=actor.user_id,
            )
        )
        session.flush()


# Fields copied from a SourceListing onto the property file created from it.
# The request may only supply the required values the listing is missing;
# nothing is ever fabricated.
_SOURCE_PROPERTY_FIELDS = (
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

_ALREADY_ADDED_MESSAGE = "you already created a property file from this listing"


def collected_personal_state(
    session: Session, actor: AuthContext, source_listing_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, Any]]:
    """Per-listing personal state for the current actor only.

    Returns {listing_id: {is_pinned, already_added, property_id}}. A pin is read
    from SourceListingPin (never from the agency inbox pins); already_added is
    true when this user already owns a property file created from the listing,
    even if the file was later soft-deleted (the DB constraint still allows only
    one file per user per source listing).
    """
    state = {
        listing_id: {
            "is_pinned": False, "already_added": False, "property_id": None, "note": None,
        }
        for listing_id in source_listing_ids
    }
    if not source_listing_ids:
        return state

    pinned_ids = set(
        session.scalars(
            select(SourceListingPin.source_listing_id).where(
                SourceListingPin.user_id == actor.user_id,
                SourceListingPin.source_listing_id.in_(source_listing_ids),
            )
        ).all()
    )
    for listing_id in pinned_ids:
        state[listing_id]["is_pinned"] = True

    prop_rows = session.execute(
        select(Property.source_listing_id, Property.id, Property.deleted_at).where(
            Property.owner_user_id == actor.user_id,
            Property.source_listing_id.in_(source_listing_ids),
        )
    ).all()
    for source_listing_id, property_id, deleted_at in prop_rows:
        state[source_listing_id]["already_added"] = True
        if deleted_at is None:
            state[source_listing_id]["property_id"] = property_id

    note_rows = session.execute(
        select(SourceListingNote.source_listing_id, SourceListingNote.text).where(
            SourceListingNote.user_id == actor.user_id,
            SourceListingNote.source_listing_id.in_(source_listing_ids),
        )
    ).all()
    for source_listing_id, text in note_rows:
        state[source_listing_id]["note"] = text

    return state


def set_collected_pin(
    session: Session, actor: AuthContext, source_listing_id: uuid.UUID, *, pinned: bool
) -> SourceListing:
    """Pin/unpin a collected listing for the current user only. Idempotent.

    Never touches ListingInboxPin: the agency inbox keeps its own pin workflow.
    """
    listing = session.get(SourceListing, source_listing_id)
    if listing is None:
        raise ListingNotFound("listing not found")
    existing = session.scalar(
        select(SourceListingPin).where(
            SourceListingPin.source_listing_id == source_listing_id,
            SourceListingPin.user_id == actor.user_id,
        )
    )
    if pinned and existing is None:
        session.add(
            SourceListingPin(
                agency_id=actor.agency_id,
                source_listing_id=source_listing_id,
                user_id=actor.user_id,
            )
        )
        session.flush()
    elif not pinned and existing is not None:
        session.delete(existing)
        session.flush()
    return listing


def add_collected_listing_to_property(
    session: Session,
    actor: AuthContext,
    source_listing_id: uuid.UUID,
    supplied: dict[str, Any],
) -> Property:
    """Create the current user's own property file from a collected listing, once.

    Only the required values the listing is missing (city/deal type) may be
    supplied; everything else is copied from the source record. The resulting
    file is owned by the actor and never touches ListingInbox.
    """
    listing = session.get(SourceListing, source_listing_id)
    if listing is None:
        raise ListingNotFound("listing not found")

    existing = session.scalar(
        select(Property.id).where(
            Property.owner_user_id == actor.user_id,
            Property.source_listing_id == source_listing_id,
        )
    )
    if existing is not None:
        raise ListingAlreadyAdded(_ALREADY_ADDED_MESSAGE)

    values = {
        name: getattr(listing, name)
        for name in _SOURCE_PROPERTY_FIELDS
        if getattr(listing, name) is not None
    }
    for name in ("city_id", "deal_type"):
        supplied_value = supplied.get(name)
        if supplied_value not in (None, ""):
            values[name] = supplied_value

    missing = [name for name in ("city_id", "deal_type") if values.get(name) is None]
    if missing:
        raise MissingPropertyValues(missing)

    try:
        prop = create_property(session, actor, values)
    except IntegrityError as exc:
        # The DB unique constraint (owner_user_id, source_listing_id) is the final
        # concurrency guard, e.g. a second browser tab racing the first request.
        session.rollback()
        raise ListingAlreadyAdded(_ALREADY_ADDED_MESSAGE) from exc

    prop.source = listing.source
    prop.source_url = listing.url
    prop.source_listing_id = listing.id
    session.flush()
    return prop


def list_collected_districts(
    session: Session,
    city_id: int,
    *,
    query: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[str]:
    """Return curated city neighborhoods plus districts observed in source listings."""
    catalog_rows = session.scalars(
        select(Neighborhood.name)
        .where(Neighborhood.city_id == city_id)
        .order_by(Neighborhood.name)
    ).all()
    rows = session.scalars(
        select(func.trim(SourceListing.district))
        .where(
            SourceListing.city_id == city_id,
            SourceListing.district.is_not(None),
            func.trim(SourceListing.district) != "",
        )
        .distinct()
        .order_by(func.trim(SourceListing.district))
    ).all()

    # Avoid showing visually equivalent district names more than once.
    unique: dict[str, str] = {}
    # Prefer neighborhoods observed in actual collected listings.
# Curated catalog entries remain available after observed districts.
    for district in [*rows, *catalog_rows]:
        key = normalize_text(district)
        if key:
            unique.setdefault(key, district)

    values = list(unique.values())

    if query:
        normalized_query = normalize_text(query)
        if normalized_query:
            values = [v for v in values if normalize_text(v).startswith(normalized_query)]

    safe_limit = min(max(limit, 1), 100)
    return values[offset : offset + safe_limit]


def list_neighborhood_preferences(
    session: Session, actor: AuthContext
):
    """Return only the current user's preferences within their agency."""
    return session.execute(
        select(NeighborhoodPreference, City.name)
        .join(City, City.id == NeighborhoodPreference.city_id)
        .where(
            NeighborhoodPreference.agency_id == actor.agency_id,
            NeighborhoodPreference.user_id == actor.user_id,
        )
        .order_by(
            City.name,
            NeighborhoodPreference.district,
            NeighborhoodPreference.mode,
        )
    ).all()


def replace_neighborhood_preferences(
    session: Session,
    actor: AuthContext,
    items: list[dict[str, Any]],
):
    """Replace the current user's complete preference set."""
    cleaned: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()

    for item in items:
        city_id = item["city_id"]
        district = " ".join(item["district"].split())
        district = district[:80]
        mode = item["mode"]

        if not district:
            raise InvalidInput("district cannot be empty")

        if mode not in ("include", "exclude"):
            raise InvalidInput("invalid neighborhood preference mode")

        if session.get(City, city_id) is None:
            raise InvalidInput("city not found")

        key = (city_id, normalize_text(district))
        if key in seen:
            raise InvalidInput(
                "a district cannot be both included and excluded or repeated"
            )
        seen.add(key)
        cleaned.append({
            "city_id": city_id,
            "district": district,
            "mode": mode,
        })

    session.execute(
        delete(NeighborhoodPreference).where(
            NeighborhoodPreference.agency_id == actor.agency_id,
            NeighborhoodPreference.user_id == actor.user_id,
        )
    )

    rows = [
        NeighborhoodPreference(
            agency_id=actor.agency_id,
            user_id=actor.user_id,
            city_id=item["city_id"],
            district=item["district"],
            mode=item["mode"],
        )
        for item in cleaned
    ]
    session.add_all(rows)
    session.flush()

    return list_neighborhood_preferences(session, actor)


def list_agency_neighborhood_exclusions(session: Session, actor: AuthContext):
    """Return the current agency's neighborhood bans. Visible to every role."""
    return session.execute(
        select(AgencyNeighborhoodExclusion, City.name)
        .join(City, City.id == AgencyNeighborhoodExclusion.city_id)
        .where(AgencyNeighborhoodExclusion.agency_id == actor.agency_id)
        .order_by(City.name, AgencyNeighborhoodExclusion.district)
    ).all()


def replace_agency_neighborhood_exclusions(
    session: Session,
    actor: AuthContext,
    items: list[dict[str, Any]],
):
    """Replace the agency's complete neighborhood-ban set. Manager only."""
    if actor.role is not Role.MANAGER:
        raise Forbidden("only a manager can change agency neighborhood exclusions")

    cleaned: list[dict[str, Any]] = []
    seen: set[tuple[int, str]] = set()

    for item in items:
        city_id = item["city_id"]
        district = " ".join(item["district"].split())
        district = district[:80]

        if not district:
            raise InvalidInput("district cannot be empty")

        if session.get(City, city_id) is None:
            raise InvalidInput("city not found")

        key = (city_id, normalize_text(district))
        if key in seen:
            raise InvalidInput("a district cannot be repeated")
        seen.add(key)
        cleaned.append({"city_id": city_id, "district": district})

    session.execute(
        delete(AgencyNeighborhoodExclusion).where(
            AgencyNeighborhoodExclusion.agency_id == actor.agency_id,
        )
    )

    rows = [
        AgencyNeighborhoodExclusion(
            agency_id=actor.agency_id,
            city_id=item["city_id"],
            district=item["district"],
        )
        for item in cleaned
    ]
    session.add_all(rows)
    session.flush()

    return list_agency_neighborhood_exclusions(session, actor)


def get_listing_note(
    session: Session, actor: AuthContext, source_listing_id: uuid.UUID
) -> str | None:
    """Return the current user's own note text for one listing, or None."""
    note = session.scalar(
        select(SourceListingNote).where(
            SourceListingNote.source_listing_id == source_listing_id,
            SourceListingNote.user_id == actor.user_id,
        )
    )
    return note.text if note else None


def set_listing_note(
    session: Session, actor: AuthContext, source_listing_id: uuid.UUID, text: str
) -> str | None:
    """Create, update, or (if text is blank) delete the current user's own note."""
    text = text.strip()
    note = session.scalar(
        select(SourceListingNote).where(
            SourceListingNote.source_listing_id == source_listing_id,
            SourceListingNote.user_id == actor.user_id,
        )
    )
    if not text:
        if note is not None:
            session.delete(note)
            session.flush()
        return None

    if note is None:
        note = SourceListingNote(
            agency_id=actor.agency_id,
            source_listing_id=source_listing_id,
            user_id=actor.user_id,
            text=text,
        )
        session.add(note)
    else:
        note.text = text
    session.flush()
    return note.text
