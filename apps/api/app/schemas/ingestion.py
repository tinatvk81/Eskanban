from datetime import datetime

from pydantic import BaseModel


class IngestionRunOut(BaseModel):
    status: str
    started_at: datetime
    finished_at: datetime | None
    records_seen: int
    listings_created: int
    listings_updated: int
    listings_marked_gone: int


class IngestionSourceOut(BaseModel):
    key: str
    label_fa: str
    label_en: str
    source_status: str
    last_run: IngestionRunOut | None


class IngestionStatusResponse(BaseModel):
    sources: list[IngestionSourceOut]
