from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_data_db, require_manager
from app.schemas.ingestion import IngestionStatusResponse
from app.services import ingestion as ingestion_service
from app.services.auth import AuthContext

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


@router.get("/status", response_model=IngestionStatusResponse)
def get_status(
    _: AuthContext = Depends(require_manager),
    db: Session = Depends(get_data_db),
) -> IngestionStatusResponse:
    return ingestion_service.get_ingestion_status(db)
