import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_context, get_data_db, require_manager
from app.core.errors import Forbidden, UserNotFound
from app.db.models import City, Role, User
from app.domain.sources import SOURCES
from app.domain.vocab import DEAL_TYPES, PROPERTY_TYPES, keys
from app.schemas.listings import (
    AddFromLinkIn,
    AddToPropertyIn,
    AddToPropertyOut,
    AgencyNeighborhoodExclusionPage,
    AgencyNeighborhoodExclusionReplaceIn,
    CollectedListingOut,
    CollectedListingPage,
    ListingAssignmentIn,
    ListingDismissIn,
    ListingEventOut,
    ListingOut,
    ListingPage,
    NeighborhoodPreferencePage,
    NeighborhoodPreferenceReplaceIn,
)
from app.schemas.properties import PropertyFields
from app.services import listings as svc
from app.services.auth import AuthContext

router = APIRouter(prefix="/listings", tags=["listings"])

SOURCE_PATTERN = "^(" + "|".join(s.key for s in SOURCES) + ")$"
DEAL_TYPE_PATTERN = "^(" + "|".join(keys(DEAL_TYPES)) + ")$"
PROPERTY_TYPE_PATTERN = "^(" + "|".join(keys(PROPERTY_TYPES)) + ")$"


def _to_out(db: Session, inbox, listing, *, is_pinned: bool = False) -> ListingOut:
    assignee = db.get(User, inbox.assigned_user_id)
    return ListingOut(
        id=inbox.id,
        source=listing.source,
        external_id=listing.external_id,
        url=listing.url,
        title=listing.title,
        owner_name=listing.owner_name,
        owner_phone=listing.owner_phone,
        seller_type=listing.seller_type,
        province_name=listing.province_name,
        city_name=listing.city_name,
        location_raw=listing.location_raw,
        address=listing.address,
        location_url=listing.location_url,
        city_id=listing.city_id,
        district=listing.district,
        deal_type=listing.deal_type,
        property_types=listing.property_types,
        land_area_m2=listing.land_area_m2,
        built_area_m2=listing.built_area_m2,
        rooms=listing.rooms,
        floor=listing.floor,
        total_floors=listing.total_floors,
        total_units=listing.total_units,
        build_year=listing.build_year,
        direction=listing.direction,
        is_corner=listing.is_corner,
        amenities=listing.amenities,
        custom_amenities=listing.custom_amenities,
        document_type=listing.document_type,
        document_note=listing.document_note,
        ownership_dang=listing.ownership_dang,
        is_divided=listing.is_divided,
        deed_scope=listing.deed_scope,
        ownership_kind=listing.ownership_kind,
        occupancy=listing.occupancy,
        vacate_date=listing.vacate_date,
        price_total=listing.price_total,
        price_per_m2=listing.price_per_m2,
        deposit=listing.deposit,
        monthly_rent=listing.monthly_rent,
        convertible_options=listing.convertible_options,
        price_status=listing.price_status,
        price_note=listing.price_note,
        contract_end_date=listing.contract_end_date,
        delivery_date=listing.delivery_date,
        payment_terms=listing.payment_terms,
        posted_at=listing.posted_at,
        is_gone=listing.is_gone,
        status=inbox.status,
        converted_property_id=inbox.converted_property_id,
        assigned_user_id=inbox.assigned_user_id,
        assigned_user_name=assignee.full_name if assignee else "—",
        is_pinned=is_pinned,
    )


def _event_out(row) -> ListingEventOut:
    event, actor, previous, assignee = row
    return ListingEventOut(
        id=event.id,
        event_type=event.event_type,
        reason=event.reason,
        actor={"id": actor.id, "full_name": actor.full_name},
        previous_assignee=(
            {"id": previous.id, "full_name": previous.full_name} if previous else None
        ),
        assignee=(
            {"id": assignee.id, "full_name": assignee.full_name} if assignee else None
        ),
        created_at=event.created_at,
    )


@router.get("/collected/sources")
def list_collected_sources(ctx: AuthContext = Depends(get_context)):
    """Return configured source labels, including retired sources."""
    return [
        {
            "key": source.key,
            "label_fa": source.label_fa,
            "label_en": source.label_en,
            "status": source.status.value,
        }
        for source in SOURCES
    ]


@router.get("/collected/districts", response_model=list[str])
def collected_districts(
    city_id: int = Query(ge=1),
    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    if db.get(City, city_id) is None:
        return []
    return svc.list_collected_districts(db, city_id, query=q, limit=limit, offset=offset)


@router.get(
    "/neighborhood-preferences",
    response_model=NeighborhoodPreferencePage,
)
def get_neighborhood_preferences(
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    rows = svc.list_neighborhood_preferences(db, ctx)
    return {
        "items": [
            {
                "city_id": preference.city_id,
                "city_name": city_name,
                "district": preference.district,
                "mode": preference.mode,
            }
            for preference, city_name in rows
        ]
    }


@router.put(
    "/neighborhood-preferences",
    response_model=NeighborhoodPreferencePage,
)
def put_neighborhood_preferences(
    body: NeighborhoodPreferenceReplaceIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    rows = svc.replace_neighborhood_preferences(
        db,
        ctx,
        [item.model_dump() for item in body.items],
    )
    db.commit()
    return {
        "items": [
            {
                "city_id": preference.city_id,
                "city_name": city_name,
                "district": preference.district,
                "mode": preference.mode,
            }
            for preference, city_name in rows
        ]
    }


@router.get(
    "/agency-neighborhood-exclusions",
    response_model=AgencyNeighborhoodExclusionPage,
)
def get_agency_neighborhood_exclusions(
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(require_manager),
):
    rows = svc.list_agency_neighborhood_exclusions(db, ctx)
    return {
        "items": [
            {
                "city_id": exclusion.city_id,
                "city_name": city_name,
                "district": exclusion.district,
            }
            for exclusion, city_name in rows
        ]
    }


@router.put(
    "/agency-neighborhood-exclusions",
    response_model=AgencyNeighborhoodExclusionPage,
)
def put_agency_neighborhood_exclusions(
    body: AgencyNeighborhoodExclusionReplaceIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(require_manager),
):
    rows = svc.replace_agency_neighborhood_exclusions(
        db,
        ctx,
        [item.model_dump() for item in body.items],
    )
    db.commit()
    return {
        "items": [
            {
                "city_id": exclusion.city_id,
                "city_name": city_name,
                "district": exclusion.district,
            }
            for exclusion, city_name in rows
        ]
    }


@router.get("/collected", response_model=CollectedListingPage)
def list_collected(
    source: str | None = Query(default=None, pattern=SOURCE_PATTERN),
    seller_type: str | None = Query(default=None, pattern="^(private_person|agency|unknown)$"),
    posted_after: date | None = Query(default=None),
    city_id: int | None = Query(default=None, ge=1),
    deal_type: str | None = Query(default=None, pattern=DEAL_TYPE_PATTERN),
    property_type: str | None = Query(default=None, pattern=PROPERTY_TYPE_PATTERN),
    district: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    rows, total = svc.list_collected_listings(
        db, source, page, page_size, seller_type=seller_type,
        posted_after=posted_after, city_id=city_id, deal_type=deal_type,
        property_type=property_type, district=district, actor=ctx,
    )
    personal = svc.collected_personal_state(db, ctx, [listing.id for listing, _ in rows])
    items = []
    for listing, inbox in rows:
        item = CollectedListingOut.model_validate(listing)
        if inbox is not None:
            assignee = db.get(User, inbox.assigned_user_id)
            item = item.model_copy(update={
                "status": inbox.status,
                "converted_property_id": inbox.converted_property_id,
                "assigned_user_id": inbox.assigned_user_id,
                "assigned_user_name": assignee.full_name if assignee else None,
            })
        # Owner contact details are shown to every advisor for collected
        # (not-yet-assigned) listings, by product decision.
        # Personal state (pin / already added) is always the current actor's own.
        state = personal[listing.id]
        item = item.model_copy(update={
            "is_pinned": state["is_pinned"],
            "already_added": state["already_added"],
            "property_id": state["property_id"],
            "note": state["note"],
        })
        items.append(item)
    total_pages = (total + page_size - 1) // page_size if total else 0
    return CollectedListingPage(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.post("/collected/{listing_id}/adopt", response_model=ListingOut, status_code=201)
def adopt_collected(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.adopt_collected_listing(db, ctx, listing_id)
    db.commit()
    pinned_ids = svc.list_pinned_inbox_ids(db, ctx, [inbox.id])
    return _to_out(db, inbox, listing, is_pinned=inbox.id in pinned_ids)

# File: apps/api/app/api/v1/listings.py
# بعد از endpoint adopt_collected اضافه کن:

@router.post("/collected/{listing_id}/hide", status_code=200)
def hide_collected(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    svc.hide_collected_listing(db, ctx, listing_id)
    db.commit()
    return {"hidden": True}


@router.post("/collected/{listing_id}/pin", status_code=200)
def pin_collected(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    svc.set_collected_pin(db, ctx, listing_id, pinned=True)
    db.commit()
    return {"pinned": True}


@router.post("/collected/{listing_id}/unpin", status_code=200)
def unpin_collected(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    svc.set_collected_pin(db, ctx, listing_id, pinned=False)
    db.commit()
    return {"pinned": False}


@router.post(
    "/collected/{listing_id}/add-to-property",
    response_model=AddToPropertyOut,
    status_code=201,
)
def add_collected_to_property(
    listing_id: uuid.UUID,
    body: AddToPropertyIn | None = None,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    prop = svc.add_collected_listing_to_property(
        db, ctx, listing_id, body.model_dump() if body is not None else {}
    )
    db.commit()
    return AddToPropertyOut(
        property_id=prop.id,
        deal_type=prop.deal_type,
        city_id=prop.city_id,
        district=prop.district,
        source=prop.source,
        source_url=prop.source_url,
    )

    
@router.get("", response_model=ListingPage)
def list_listings(
    status: str | None = Query(default=None, pattern="^(new|dismissed|converted)$"),
    assigned_user_id: uuid.UUID | None = None,
    source: str | None = Query(default=None, pattern=SOURCE_PATTERN),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    if assigned_user_id is not None and ctx.role is not Role.MANAGER:
        raise Forbidden("only a manager can filter by assigned user")
    if assigned_user_id is not None:
        assignee = db.get(User, assigned_user_id)
        if assignee is None or not assignee.is_active:
            raise UserNotFound("user not found")
    search = q.strip() if q and q.strip() else None
    rows, total = svc.list_listings(
        db, ctx, status, page, page_size, assigned_user_id,
        source=source, query=search,
    )
    pinned_ids = svc.list_pinned_inbox_ids(db, ctx, [inbox.id for inbox, _ in rows])
    items = [
        _to_out(db, inbox, listing, is_pinned=inbox.id in pinned_ids)
        for inbox, listing in rows
    ]
    total_pages = (total + page_size - 1) // page_size if total else 0
    return ListingPage(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


@router.post("/from-link", response_model=ListingOut, status_code=201)
def add_from_link(
    body: AddFromLinkIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.add_from_link(db, ctx, body.model_dump())
    db.commit()
    pinned_ids = svc.list_pinned_inbox_ids(db, ctx, [inbox.id])
    return _to_out(db, inbox, listing, is_pinned=inbox.id in pinned_ids)


@router.post("/{listing_id}/dismiss", response_model=ListingOut)
def dismiss(
    listing_id: uuid.UUID,
    body: ListingDismissIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.dismiss_listing(db, ctx, listing_id, body.reason)
    db.commit()
    return _to_out(db, inbox, listing)


@router.post("/{listing_id}/pin", response_model=ListingOut)
def pin_listing(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.set_listing_pin(db, ctx, listing_id, pinned=True)
    db.commit()
    pinned_ids = svc.list_pinned_inbox_ids(db, ctx, [inbox.id])
    return _to_out(db, inbox, listing, is_pinned=inbox.id in pinned_ids)


@router.post("/{listing_id}/unpin", response_model=ListingOut)
def unpin_listing(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.set_listing_pin(db, ctx, listing_id, pinned=False)
    db.commit()
    pinned_ids = svc.list_pinned_inbox_ids(db, ctx, [inbox.id])
    return _to_out(db, inbox, listing, is_pinned=inbox.id in pinned_ids)


@router.post("/{listing_id}/assign", response_model=ListingOut)
def assign(
    listing_id: uuid.UUID,
    body: ListingAssignmentIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(require_manager),
):
    inbox, listing = svc.reassign_listing(db, ctx, listing_id, body.assigned_user_id)
    db.commit()
    return _to_out(db, inbox, listing)


@router.get("/{listing_id}/history", response_model=list[ListingEventOut])
def history(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    return [_event_out(row) for row in svc.list_listing_history(db, ctx, listing_id)]


@router.post("/{listing_id}/convert", status_code=201)
def convert(
    listing_id: uuid.UUID,
    body: PropertyFields,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    prop = svc.convert_listing(db, ctx, listing_id, body.model_dump(exclude_unset=True))
    db.commit()
    return {"id": str(prop.id)}


class ListingNoteIn(BaseModel):
    text: str = Field(max_length=1000)


class ListingNoteOut(BaseModel):
    text: str | None


@router.get("/collected/{listing_id}/note", response_model=ListingNoteOut)
def get_collected_note(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    text = svc.get_listing_note(db, ctx, listing_id)
    return ListingNoteOut(text=text)


@router.put("/collected/{listing_id}/note", response_model=ListingNoteOut)
def put_collected_note(
    listing_id: uuid.UUID,
    body: ListingNoteIn,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    text = svc.set_listing_note(db, ctx, listing_id, body.text)
    db.commit()
    return ListingNoteOut(text=text)
