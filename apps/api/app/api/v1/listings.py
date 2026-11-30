import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_context, get_data_db
from app.domain.sources import SOURCES
from app.domain.vocab import DEAL_TYPES, PROPERTY_TYPES, keys
from app.schemas.listings import (
    AddFromLinkIn,
    CollectedListingOut,
    CollectedListingPage,
    ListingOut,
    ListingPage,
)
from app.schemas.properties import PropertyFields
from app.services import listings as svc
from app.services.auth import AuthContext

router = APIRouter(prefix="/listings", tags=["listings"])

SOURCE_PATTERN = "^(" + "|".join(s.key for s in SOURCES) + ")$"
DEAL_TYPE_PATTERN = "^(" + "|".join(keys(DEAL_TYPES)) + ")$"
PROPERTY_TYPE_PATTERN = "^(" + "|".join(keys(PROPERTY_TYPES)) + ")$"


def _to_out(inbox, listing) -> ListingOut:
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
    )





@router.get("/collected/sources")
def list_collected_sources(
    ctx: AuthContext = Depends(get_context),
):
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


@router.get("/collected", response_model=CollectedListingPage)
def list_collected(
    source: str | None = Query(default=None, pattern=SOURCE_PATTERN),
    seller_type: str | None = Query(
        default=None, pattern="^(private_person|agency|unknown)$"
    ),
    posted_after: date | None = Query(default=None),
    city_id: int | None = Query(default=None, ge=1),
    deal_type: str | None = Query(default=None, pattern=DEAL_TYPE_PATTERN),
    property_type: str | None = Query(
        default=None, pattern=PROPERTY_TYPE_PATTERN
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    rows, total = svc.list_collected_listings(
        db,
        source,
        page,
        page_size,
        seller_type=seller_type,
        posted_after=posted_after,
        city_id=city_id,
        deal_type=deal_type,
        property_type=property_type,
    )
    items = []
    for listing, inbox in rows:
        item = CollectedListingOut.model_validate(listing)
        if inbox is not None:
            item = item.model_copy(
                update={
                    "status": inbox.status,
                    "converted_property_id": inbox.converted_property_id,
                }
            )
        items.append(item)

    total_pages = (total + page_size - 1) // page_size if total else 0
    return CollectedListingPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post(
    "/collected/{listing_id}/adopt",
    response_model=ListingOut,
    status_code=201,
)
def adopt_collected(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.adopt_collected_listing(db, listing_id)
    db.commit()
    return _to_out(inbox, listing)


@router.get("", response_model=ListingPage)
def list_listings(
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    rows, total = svc.list_listings(db, status, page, page_size)
    items = [_to_out(inbox, listing) for inbox, listing in rows]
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
    return _to_out(inbox, listing)


@router.post("/{listing_id}/dismiss", response_model=ListingOut)
def dismiss(
    listing_id: uuid.UUID,
    db: Session = Depends(get_data_db),
    ctx: AuthContext = Depends(get_context),
):
    inbox, listing = svc.dismiss_listing(db, listing_id)
    db.commit()
    return _to_out(inbox, listing)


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
