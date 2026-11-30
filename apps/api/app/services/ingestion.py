from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import SourceIngestionRun
from app.domain.sources import SOURCES


def get_ingestion_status(db: Session) -> dict:
    """Return registry metadata and the latest operational run per source.

    SourceIngestionRun is global operational metadata, not tenant-owned.
    The caller must enforce manager authorization.
    """
    runs = db.scalars(
        select(SourceIngestionRun).order_by(
            SourceIngestionRun.source.asc(),
            SourceIngestionRun.started_at.desc(),
            SourceIngestionRun.id.desc(),
        )
    ).all()

    latest_by_source = {}
    for run in runs:
        latest_by_source.setdefault(run.source, run)

    sources = []
    for source in SOURCES:
        run = latest_by_source.get(source.key)
        last_run = None

        if run is not None:
            last_run = {
                "status": run.status,
                "started_at": run.started_at,
                "finished_at": run.finished_at,
                "records_seen": run.records_seen,
                "listings_created": run.listings_created,
                "listings_updated": run.listings_updated,
                "listings_marked_gone": run.listings_marked_gone,
            }

        sources.append(
            {
                "key": source.key,
                "label_fa": source.label_fa,
                "label_en": source.label_en,
                "source_status": source.status.value,
                "last_run": last_run,
            }
        )

    return {"sources": sources}
