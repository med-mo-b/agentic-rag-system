"""Health and monitoring endpoints."""
from fastapi import APIRouter, Request

router = APIRouter(tags=["monitoring"])


@router.get("/health")
async def health_check(request: Request):
    """Health check endpoint."""
    qdrant_client = request.app.state.qdrant_client
    docling_processor = request.app.state.docling_processor
    embedding_service = request.app.state.embedding_service
    return {
        "status": "healthy",
        "service": "ingestion-service",
        "qdrant_connected": await qdrant_client.check_connection(),
        "docling_connected": await docling_processor.check_connection(),
        "embedding_connected": await embedding_service.check_connection(),
    }


@router.get("/stats")
async def get_stats(request: Request):
    """Get ingestion statistics."""
    qdrant_client = request.app.state.qdrant_client
    embedding_service = request.app.state.embedding_service
    stats = await qdrant_client.get_collection_stats()
    embedding_info = await embedding_service.get_info()
    return {
        "qdrant": stats,
        "embedding_model": embedding_info,
    }
