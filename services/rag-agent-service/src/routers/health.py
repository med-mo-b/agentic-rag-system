"""Health and monitoring endpoints."""
from fastapi import APIRouter, Request

router = APIRouter(tags=["monitoring"])


@router.get("/health")
async def health_check(request: Request):
    """Health check endpoint."""
    qdrant_client = request.app.state.qdrant_client
    llm_service = request.app.state.llm_service
    rag_agent = getattr(request.app.state, "rag_agent", None)
    file_organizer_agent = getattr(request.app.state, "file_organizer_agent", None)
    return {
        "status": "healthy",
        "service": "rag-agent-service",
        "qdrant_connected": await qdrant_client.check_connection(),
        "llm_connected": await llm_service.check_connection(),
        "agents_initialized": rag_agent is not None and file_organizer_agent is not None,
    }


@router.get("/stats")
async def get_stats(request: Request):
    """Get service statistics."""
    qdrant_client = request.app.state.qdrant_client
    rag_agent = getattr(request.app.state, "rag_agent", None)
    file_organizer_agent = getattr(request.app.state, "file_organizer_agent", None)
    return {
        "qdrant_stats": await qdrant_client.get_collection_stats(),
        "agents": {
            "rag_agent": "initialized" if rag_agent else "not_initialized",
            "file_organizer_agent": "initialized" if file_organizer_agent else "not_initialized",
        },
    }
