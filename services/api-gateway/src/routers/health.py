"""Aggregated health check endpoint."""
import logging
from fastapi import APIRouter, Request

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check(request: Request):
    """Aggregated health check for gateway and downstream services."""
    client = request.app.state.http_client
    urls = {
        "ingestion": request.app.state.ingestion_service_url,
        "rag_agent": request.app.state.rag_agent_url,
    }
    health_status = {"gateway": "healthy", "services": {}}
    for name, base_url in urls.items():
        try:
            response = await client.get(f"{base_url}/health")
            health_status["services"][name] = (
                "healthy" if response.status_code == 200 else "unhealthy"
            )
        except Exception:
            health_status["services"][name] = "unreachable"
    return health_status
