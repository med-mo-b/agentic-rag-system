"""Proxy endpoints to backend services."""
import logging
from fastapi import APIRouter, HTTPException, Request

import httpx

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["proxy"])


def get_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client


def get_urls(request: Request):
    return {
        "ingestion": request.app.state.ingestion_service_url,
        "rag_agent": request.app.state.rag_agent_url,
        "orchestrator": request.app.state.orchestrator_url,
    }


@router.post("/ingest")
async def ingest_file(request: Request):
    """Proxy to ingestion service."""
    body = await request.json()
    client = get_client(request)
    url = get_urls(request)["ingestion"]
    try:
        response = await client.post(f"{url}/ingest/", json=body)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error("Error calling ingestion service: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/query")
async def query_rag(request: Request):
    """Proxy to RAG agent service."""
    body = await request.json()
    client = get_client(request)
    url = get_urls(request)["rag_agent"]
    try:
        response = await client.post(f"{url}/query/", json=body)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error("Error calling RAG agent: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/organize-files")
async def organize_files(request: Request):
    """Proxy to RAG agent for file organization."""
    body = await request.json()
    client = get_client(request)
    url = get_urls(request)["rag_agent"]
    try:
        response = await client.post(f"{url}/organize-files/", json=body)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error("Error organizing files: %s", e)
        raise HTTPException(status_code=500, detail=str(e)) from e
