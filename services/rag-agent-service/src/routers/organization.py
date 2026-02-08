"""File organization endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Request

from ..schemas import FileOrganizationRequest, FileOrganizationResponse
from ..agents.file_organizer_agent import FileOrganizerAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/organize-files", tags=["organization"])


def get_file_organizer_agent(request: Request) -> FileOrganizerAgent:
    """Dependency: get file organizer agent from app state."""
    agent = getattr(request.app.state, "file_organizer_agent", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="File organizer agent not initialized")
    return agent


@router.post("/", response_model=FileOrganizationResponse)
async def organize_files(
    req_body: FileOrganizationRequest,
    request: Request,
    agent: FileOrganizerAgent = Depends(get_file_organizer_agent),
):
    """
    Organize files based on content analysis.

    Uses the RAG agent to analyze file contents and organize them
    according to the specified strategy. Publishes files.organized on NATS.
    """
    try:
        logger.info("Processing file organization request: %s", req_body.source_path)
        result = await agent.organize_files(
            source_path=req_body.source_path,
            strategy=req_body.strategy,
            dry_run=req_body.dry_run,
        )
        broker = getattr(request.app.state, "broker", None)
        if broker is not None:
            await broker.publish(result.model_dump_json(), subject="files.organized")
        return result
    except Exception as e:
        logger.error("Error organizing files: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e
