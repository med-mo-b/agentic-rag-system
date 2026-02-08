"""RAG query endpoints."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Request

from ..schemas import QueryRequest, QueryResponse
from ..agents.rag_agent import RAGAgent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["rag"])


def get_rag_agent(request: Request) -> RAGAgent:
    """Dependency: get RAG agent from app state (set in lifespan)."""
    agent = getattr(request.app.state, "rag_agent", None)
    if agent is None:
        raise HTTPException(status_code=503, detail="RAG Agent not initialized")
    return agent


@router.post("/", response_model=QueryResponse)
async def query_rag(
    request: QueryRequest,
    agent: RAGAgent = Depends(get_rag_agent),
):
    """
    Query the RAG system.

    Performs RAG retrieval to answer questions based on ingested documents.
    """
    try:
        logger.info("Processing query: %s...", request.query[:50])
        response = await agent.query(
            query=request.query,
            top_k=request.top_k,
            filters=request.filters,
        )
        return response
    except Exception as e:
        logger.error("Error processing query: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e
