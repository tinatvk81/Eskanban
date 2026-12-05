"""Optional polling worker for approved listing sources.

The worker is opt-in through both the global ingestion kill switch and its
independent scheduler switch. SourceStatus.ENABLED remains a separate gate.
"""

from __future__ import annotations

import argparse
import logging
import time
from collections.abc import Sequence

from app.cli import cmd_ingest
from app.core.config import get_settings
from app.domain import sources as source_registry
from app.domain.sources import SourceStatus
from app.ingest.registry import CONNECTORS

logger = logging.getLogger(__name__)


def parse_source_keys(value: str) -> tuple[str, ...]:
    """Parse comma-separated source keys, preserving order and removing duplicates."""
    return tuple(dict.fromkeys(key.strip().lower() for key in value.split(",") if key.strip()))


def run_cycle(source_keys: Sequence[str]) -> None:
    """Run one cycle, skipping unknown, unapproved, or unregistered sources."""
    for source_key in source_keys:
        info = source_registry.get(source_key)
        if info is None:
            logger.error("Unknown configured ingestion source: %s", source_key)
            continue

        if info.status != SourceStatus.ENABLED:
            logger.info(
                "Skipping source %s: status is %s",
                source_key,
                info.status.value,
            )
            continue

        if source_key not in CONNECTORS:
            logger.warning("Skipping source %s: no connector is registered", source_key)
            continue

        try:
            result = cmd_ingest(argparse.Namespace(source=source_key), "")
        except Exception:
            logger.exception("Ingestion failed for source %s", source_key)
        else:
            logger.info("%s", result)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = get_settings()

    if not settings.ingestion_enabled:
        logger.warning("Ingestion worker is idle: global ingestion kill switch is off")
        return 0

    if not settings.ingestion_scheduler_enabled:
        logger.info("Ingestion worker is idle: scheduler is disabled")
        return 0

    source_keys = parse_source_keys(settings.ingestion_sources)
    if not source_keys:
        logger.error("No sources configured in ESKANBAN_INGESTION_SOURCES")
        return 2

    unknown = [key for key in source_keys if source_registry.get(key) is None]
    if unknown:
        logger.error("Unknown configured source keys: %s", ", ".join(unknown))
        return 2

    logger.info(
        "Starting ingestion worker: sources=%s interval=%ss",
        ",".join(source_keys),
        settings.ingestion_interval_seconds,
    )

    try:
        while True:
            run_cycle(source_keys)
            time.sleep(settings.ingestion_interval_seconds)
    except KeyboardInterrupt:
        logger.info("Ingestion worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
