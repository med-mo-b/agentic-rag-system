"""
RAG Agent Service - Implements RAG retrieval and agentic file organization
"""
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from faststream.nats import NatsBroker

from .config import settings
from .schemas import (
    QueryRequest, QueryResponse,
    FileOrganizationRequest, FileOrganizationResponse
)
from .agents.rag_agent import RAGAgent
from .agents.file_organizer_agent import FileOrganizerAgent
from .services.retrieval_service import RetrievalService
from .services.llm_service import LLMService
from .clients.qdrant_client import QdrantClientWrapper

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize components
broker = NatsBroker(settings.NATS_URL)
qdrant_client = QdrantClientWrapper(
    url=settings.QDRANT_URL,
    collection_name=settings.COLLECTION_NAME
)
llm_service = LLMService(vllm_url=settings.VLLM_URL)
retrieval_service = RetrievalService(
    qdrant_client=qdrant_client,
    llm_service=llm_service
)

# Initialize agents
rag_agent: Optional[RAGAgent] = None
file_organizer_agent: Optional[FileOrganizerAgent] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the application"""
    global rag_agent, file_organizer_agent
    
    # Startup
    logger.info("Starting RAG Agent Service")
    await broker.start()
    await qdrant_client.initialize()
    
    # Initialize agents
    rag_agent = RAGAgent(
        retrieval_service=retrieval_service,
        llm_service=llm_service
    )
    file_organizer_agent = FileOrganizerAgent(
        rag_agent=rag_agent,
        base_path=settings.NAS_BASE_PATH
    )
    
    logger.info("RAG Agent Service started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down RAG Agent Service")
    await broker.close()
    logger.info("RAG Agent Service stopped")


app = FastAPI(
    title="RAG Agent Service",
    description="RAG retrieval and agentic file organization service",
    version="0.1.0",
    lifespan=lifespan
)


@app.post("/query", response_model=QueryResponse)
async def query_rag(request: QueryRequest):
    """
    Query the RAG system
    
    This endpoint performs RAG retrieval to answer questions based on
    ingested documents.
    """
    try:
        logger.info(f"Processing query: {request.query[:50]}...")
        
        response = await rag_agent.query(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error processing query: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/organize-files", response_model=FileOrganizationResponse)
async def organize_files(request: FileOrganizationRequest):
    """
    Organize files based on content analysis
    
    This endpoint uses the RAG agent to analyze file contents and
    organize them according to the specified strategy.
    """
    try:
        logger.info(f"Processing file organization request: {request.source_path}")
        
        result = await file_organizer_agent.organize_files(
            source_path=request.source_path,
            strategy=request.strategy,
            dry_run=request.dry_run
        )
        
        # Publish completion event
        await broker.publish(
            result.model_dump_json(),
            subject="files.organized"
        )
        
        return result
        
    except Exception as e:
        logger.error(f"Error organizing files: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@broker.subscriber("query.request")
async def handle_query_request(message: str):
    """Handle query requests from NATS"""
    try:
        request = QueryRequest.model_validate_json(message)
        response = await rag_agent.query(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters
        )
        
        # Publish response
        await broker.publish(
            response.model_dump_json(),
            subject="query.response"
        )
        
    except Exception as e:
        logger.error(f"Error handling query request: {e}", exc_info=True)
        await broker.publish(
            f'{{"error": "{str(e)}"}}',
            subject="query.error"
        )


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "rag-agent-service",
        "qdrant_connected": await qdrant_client.check_connection(),
        "llm_connected": await llm_service.check_connection()
    }


@app.get("/stats")
async def get_stats():
    """Get service statistics"""
    return {
        "qdrant_stats": await qdrant_client.get_collection_stats(),
        "agents": {
            "rag_agent": "initialized" if rag_agent else "not_initialized",
            "file_organizer_agent": "initialized" if file_organizer_agent else "not_initialized"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)