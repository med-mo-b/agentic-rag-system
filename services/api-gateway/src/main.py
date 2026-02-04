"""
API Gateway - Single entry point for all services
"""
import logging
from fastapi import FastAPI, HTTPException
import httpx

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="API Gateway", version="0.1.0")

# Service URLs (from environment)
import os
INGESTION_SERVICE_URL = os.getenv("INGESTION_SERVICE_URL", "http://ingestion-service:8000")
RAG_AGENT_URL = os.getenv("RAG_AGENT_URL", "http://rag-agent:8000")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://task-orchestrator:8000")

client = httpx.AsyncClient(timeout=120.0)


@app.post("/api/ingest")
async def ingest_file(request: dict):
    """Proxy to ingestion service"""
    try:
        response = await client.post(f"{INGESTION_SERVICE_URL}/ingest", json=request)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error calling ingestion service: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/query")
async def query_rag(request: dict):
    """Proxy to RAG agent service"""
    try:
        response = await client.post(f"{RAG_AGENT_URL}/query", json=request)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error calling RAG agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/organize-files")
async def organize_files(request: dict):
    """Proxy to RAG agent for file organization"""
    try:
        response = await client.post(f"{RAG_AGENT_URL}/organize-files", json=request)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Error organizing files: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    health_status = {
        "gateway": "healthy",
        "services": {}
    }
    
    # Check each service
    try:
        response = await client.get(f"{INGESTION_SERVICE_URL}/health")
        health_status["services"]["ingestion"] = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        health_status["services"]["ingestion"] = "unreachable"
    
    try:
        response = await client.get(f"{RAG_AGENT_URL}/health")
        health_status["services"]["rag_agent"] = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        health_status["services"]["rag_agent"] = "unreachable"
    
    return health_status


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)