"""Ingestion endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Request

from ..schemas import IngestionRequest, IngestionResponse
from ..services.ingestion_orchestrator import IngestionOrchestrator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ingest", tags=["ingestion"])


def get_orchestrator(request: Request) -> IngestionOrchestrator:
    """Dependency: get ingestion orchestrator from app state."""
    orch = getattr(request.app.state, "ingestion", None)
    if orch is None:
        raise HTTPException(status_code=503, detail="Ingestion service not initialized")
    return orch


@router.post("/", response_model=IngestionResponse)
async def ingest_file(
    req_body: IngestionRequest,
    orchestrator: IngestionOrchestrator = Depends(get_orchestrator),
):
    """
    Manually trigger ingestion of a file.

    Allows manual triggering of file ingestion outside of the automatic
    file monitoring system.
    """
    try:
        result = await orchestrator.process_file(req_body.file_path)
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error or "Ingestion failed")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error in manual ingestion: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e
