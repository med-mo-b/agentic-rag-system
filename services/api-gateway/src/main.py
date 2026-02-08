"""
API Gateway - Single entry point for all services
"""
import logging
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from .routers import proxy as proxy_router
from .routers import health as health_router
from .routers import file_management as file_management_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

INGESTION_SERVICE_URL = os.getenv("INGESTION_SERVICE_URL", "http://ingestion-service:8000")
RAG_AGENT_URL = os.getenv("RAG_AGENT_URL", "http://rag-agent:8000")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://task-orchestrator:8000")

client = httpx.AsyncClient(timeout=120.0)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.http_client = client
    app.state.ingestion_service_url = INGESTION_SERVICE_URL
    app.state.rag_agent_url = RAG_AGENT_URL
    app.state.orchestrator_url = ORCHESTRATOR_URL
    yield
    await client.aclose()


app = FastAPI(title="API Gateway", version="0.1.0", lifespan=lifespan)

app.include_router(health_router.router)
app.include_router(proxy_router.router)
app.include_router(file_management_router.router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
