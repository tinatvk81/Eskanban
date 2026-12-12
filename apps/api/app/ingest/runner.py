"""Run one source ingestion (F7 S2.4).

All raw records are fetched and mapped before the first database write.
The caller owns the transaction (commit or rollback).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError, InvalidInput
from app.domain import sources as source_registry
from app.domain.sources import SourceStatus
from app.ingest.contracts import FetchDegraded, NormalizedListing, OutOfScopeListing
from app.ingest.mapper import map_raw_listing
from app.ingest.registry import CONNECTORS, ConnectorFactory
from app.ingest.service import IngestResult, ingest_listings


class IngestionDisabled(DomainError):
    code = "ingestion_disabled"


class SourceNotEnabled(DomainError):
    code = "source_not_enabled"


class ConnectorMissing(DomainError):
    code = "connector_missing"


class ConnectorFailed(DomainError):
    code = "connector_failed"


def validate_source(source_key: str) -> ConnectorFactory:
    """Check all execution gates and return the registered connector factory."""
    if not get_settings().ingestion_enabled:
        raise IngestionDisabled(
            "source ingestion is switched off (set ESKANBAN_INGESTION_ENABLED=true)"
        )

    info = source_registry.get(source_key)
    if info is None:
        raise InvalidInput(f"unknown source '{source_key}'")
    if info.status != SourceStatus.ENABLED:
        raise SourceNotEnabled(f"source '{source_key}' is {info.status.value}, not enabled")

    factory = CONNECTORS.get(source_key)
    if factory is None:
        raise ConnectorMissing(f"no connector is registered for source '{source_key}'")

    return factory


def _fetch_and_map(
    source_key: str, factory: ConnectorFactory
) -> tuple[list[NormalizedListing], list[OutOfScopeListing], list[FetchDegraded]]:
    try:
        connector = factory()
        raw_records = list(connector.fetch_listings())
    except DomainError:
        raise
    except Exception as exc:
        raise ConnectorFailed(f"{type(exc).__name__}: {exc}") from exc

    if connector.source_key != source_key:
        raise ConnectorFailed(
            f"connector reports source '{connector.source_key}', expected '{source_key}'"
        )

    items: list[NormalizedListing] = []
    out_of_scope: list[OutOfScopeListing] = []
    degraded: list[FetchDegraded] = []
    for index, raw in enumerate(raw_records, start=1):
        if isinstance(raw, FetchDegraded):
            if raw.source != source_key:
                raise ConnectorFailed(
                    "degraded-fetch observation reports source "
                    f"'{raw.source}', expected '{source_key}'"
                )
            degraded.append(raw)
            continue
        if isinstance(raw, OutOfScopeListing):
            if raw.source != source_key:
                raise ConnectorFailed(
                    "out-of-scope observation reports source "
                    f"'{raw.source}', expected '{source_key}'"
                )
            out_of_scope.append(raw)
            continue
        try:
            items.append(map_raw_listing(source_key, raw))
        except (ValueError, TypeError) as exc:
            raise InvalidInput(f"record {index}: {exc}") from exc
    return items, out_of_scope, degraded


def run_source(
    session: Session,
    source_key: str,
    *,
    connector_factory: ConnectorFactory | None = None,
) -> IngestResult:
    """Ingest one source. Does not commit.

    The CLI may pass a factory returned by validate_source() after recording
    the run in its own transaction. Other callers can omit it and get the
    normal gate checks.
    """
    factory = connector_factory or validate_source(source_key)
    items, out_of_scope, degraded = _fetch_and_map(source_key, factory)
    return ingest_listings(session, items, out_of_scope=out_of_scope, degraded=degraded)
