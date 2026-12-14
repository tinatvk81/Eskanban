"""Persist normalized public listing data and append compact field evidence."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import Enum
from uuid import UUID

from sqlalchemy import delete, func, literal_column, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import City, SourceListing, SourceListingFieldEvidence
from app.ingest.contracts import FetchDegraded, NormalizedListing, OutOfScopeListing

_KEY_FIELDS = ("source", "external_id")
_METADATA_FIELDS = {"observed_fields", "field_evidence"}
_COLUMN_NAMES = set(SourceListing.__table__.c.keys())
_CONTENT_FIELDS = tuple(
    item.name
    for item in fields(NormalizedListing)
    if item.name in _COLUMN_NAMES and item.name not in _KEY_FIELDS
)
UNMAPPED_FIELDS = tuple(
    item.name
    for item in fields(NormalizedListing)
    if item.name not in _COLUMN_NAMES and item.name not in _METADATA_FIELDS
)


@dataclass(frozen=True, slots=True)
class IngestResult:
    seen: int
    created: int
    updated: int
    restored: int
    marked_gone: int = 0
    degraded: int = 0


def _json_value(value: object) -> object:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_value(item) for item in value]
    return value


def _observed_fields(item: NormalizedListing) -> set[str]:
    if item.observed_fields is None:
        # Backwards-compatible construction for existing internal callers/tests.
        return set(_CONTENT_FIELDS)
    return (set(item.observed_fields) | {"url"}) & set(_CONTENT_FIELDS)


def _row(item: NormalizedListing) -> dict[str, object]:
    observed = _observed_fields(item)
    row: dict[str, object] = {
        "source": item.source,
        "external_id": item.external_id,
        "url": item.url,
    }
    for name in observed:
        value = getattr(item, name)
        row[name] = list(value) if isinstance(value, tuple) else value
    return row


def _save_evidence(session: Session, listing_id: UUID, item: NormalizedListing) -> None:
    batch_values: dict[str, list[object]] = {}
    for evidence in item.field_evidence:
        value = _json_value(evidence.value)
        previous_values = session.scalars(
            select(SourceListingFieldEvidence.observed_value).where(
                SourceListingFieldEvidence.source_listing_id == listing_id,
                SourceListingFieldEvidence.field_name == evidence.field_name,
            )
        ).all()
        known_values = [*_json_value(previous_values), *batch_values.get(evidence.field_name, [])]
        conflict = any(previous != value for previous in known_values)
        session.add(
            SourceListingFieldEvidence(
                source_listing_id=listing_id,
                field_name=evidence.field_name,
                observed_value=value,
                source_section=evidence.source_section,
                extraction_method=evidence.extraction_method,
                confidence=evidence.confidence,
                conflict_detected=conflict,
            )
        )
        batch_values.setdefault(evidence.field_name, []).append(value)


def ingest_listings(
    session: Session,
    listings: Iterable[NormalizedListing],
    *,
    out_of_scope: Iterable[OutOfScopeListing] = (),
    degraded: Iterable[FetchDegraded] = (),
    now: datetime | None = None,
) -> IngestResult:
    """Upsert by source identity; missing fields preserve previous values.

    Explicitly observed empty values are persisted as NULL/empty collections. Evidence
    is append-only. The caller owns the transaction and this function never touches
    listing_inbox or Property.
    """
    moment = now or datetime.now(UTC)
    seen = created = updated = restored = marked_gone = 0
    active_keys: set[tuple[str, str]] = set()
    out_of_scope_items = list(out_of_scope)

    # city_id is never set by connectors (they only observe city_name as free
    # text) and is resolved here by an exact name match against `cities`,
    # never a fuzzy guess. Scoped to Mashhad only for now: every connector
    # that currently feeds this function already rejects non-Mashhad
    # listings as out-of-scope before reaching here, so this lookup cannot
    # misattribute a listing to the wrong city. Extend this mapping (or
    # resolve from a city slug instead of a bare name) if a second city is
    # ever added.
    mashhad_id = session.scalar(select(City.id).where(City.name == "مشهد"))

    for item in listings:
        seen += 1
        active_keys.add((item.source, item.external_id))
        existing = session.execute(
            select(SourceListing.id, SourceListing.is_gone).where(
                SourceListing.source == item.source,
                SourceListing.external_id == item.external_id,
            )
        ).one_or_none()
        was_gone = bool(existing.is_gone) if existing else False

        row = _row(item)
        if row.get("city_id") is None and mashhad_id is not None and row.get("city_name") == "مشهد":
            row["city_id"] = mashhad_id

        stmt = insert(SourceListing).values(
            **row,
            first_seen_at=moment,
            last_seen_at=moment,
            is_gone=False,
            gone_at=None,
        )
        update_values: dict[str, object] = {
            name: getattr(stmt.excluded, name)
            for name in _observed_fields(item)
            if name not in _KEY_FIELDS
        }
        if "city_id" in row:
            # Not necessarily declared as "observed" by the connector, but
            # always safe to (re)apply on an existing row too, so a row
            # ingested before this resolution existed self-heals on its
            # next ingestion cycle instead of staying permanently NULL.
            update_values["city_id"] = stmt.excluded.city_id
        update_values.update(last_seen_at=moment, is_gone=False, gone_at=None)
        stmt = stmt.on_conflict_do_update(
            index_elements=list(_KEY_FIELDS), set_=update_values
        ).returning(SourceListing.id, literal_column("(xmax = 0)").label("inserted"))
        listing_id, inserted = session.execute(stmt).one()
        if inserted:
            created += 1
        else:
            updated += 1
            if was_gone:
                restored += 1
        _save_evidence(session, listing_id, item)

    processed_out_of_scope: set[tuple[str, str]] = set()
    for observation in out_of_scope_items:
        seen += 1
        key = (observation.source, observation.external_id)
        if key in active_keys or key in processed_out_of_scope:
            continue
        processed_out_of_scope.add(key)
        result = session.execute(
            update(SourceListing)
            .where(
                SourceListing.source == observation.source,
                SourceListing.external_id == observation.external_id,
                SourceListing.is_gone.is_(False),
            )
            .values(is_gone=True, gone_at=moment)
            .returning(SourceListing.id)
        )
        if result.scalar_one_or_none() is not None:
            marked_gone += 1

    # FetchDegraded records are not confirmed removals or valid listings --
    # they never touch the database; they are only counted so the next
    # scheduled cycle's retry behavior is visible in the run result.
    degraded_count = 0
    for _ in degraded:
        seen += 1
        degraded_count += 1

    return IngestResult(
        seen=seen,
        created=created,
        updated=updated,
        restored=restored,
        marked_gone=marked_gone,
        degraded=degraded_count,
    )


def _gone_retention_cutoff(now: datetime | None, retention_days: int) -> datetime:
    if retention_days < 1:
        raise ValueError("retention_days must be at least 1")
    moment = now or datetime.now(UTC)
    return moment - timedelta(days=retention_days)


def count_expired_gone_listings(
    session: Session,
    *,
    now: datetime | None = None,
    retention_days: int = 90,
) -> int:
    """Count Gone listings that meet the retention cutoff without deleting them."""
    cutoff = _gone_retention_cutoff(now, retention_days)
    return int(
        session.scalar(
            select(func.count())
            .select_from(SourceListing)
            .where(
                SourceListing.is_gone.is_(True),
                SourceListing.gone_at.is_not(None),
                SourceListing.gone_at <= cutoff,
            )
        )
        or 0
    )


def purge_expired_gone_listings(
    session: Session,
    *,
    now: datetime | None = None,
    retention_days: int = 90,
) -> int:
    """Delete Gone source listings past retention; FK cascades remove Inbox/Evidence."""
    cutoff = _gone_retention_cutoff(now, retention_days)
    deleted_ids = session.scalars(
        delete(SourceListing)
        .where(
            SourceListing.is_gone.is_(True),
            SourceListing.gone_at.is_not(None),
            SourceListing.gone_at <= cutoff,
        )
        .returning(SourceListing.id)
    ).all()
    return len(deleted_ids)
