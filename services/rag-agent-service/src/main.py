"""
RAG Agent Service - Implements RAG retrieval and agentic file organization
"""
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from faststream.nats import NatsBroker

from .config import settings
from .schemas import QueryRequest
from .agents.rag_agent import RAGAgent
from .agents.file_organizer_agent import FileOrganizerAgent
from .services.retrieval_service import RetrievalService
from .services.llm_service import LLMService
from .clients.qdrant_client import QdrantClientWrapper
from .routers import query as query_router
from .routers import organization as organization_router
from .routers import health as health_router

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

broker = NatsBroker(settings.NATS_URL)
qdrant_client = QdrantClientWrapper(
    url=settings.QDRANT_URL,
    collection_name=settings.COLLECTION_NAME,
)
llm_service = LLMService(vllm_url=settings.VLLM_URL)
retrieval_service = RetrievalService(
    qdrant_client=qdrant_client,
    llm_service=llm_service,
)

rag_agent: Optional[RAGAgent] = None
file_organizer_agent: Optional[FileOrganizerAgent] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the application."""
    global rag_agent, file_organizer_agent

    logger.info("Starting RAG Agent Service")
    await broker.start()
    await qdrant_client.initialize()

    rag_agent = RAGAgent(
        retrieval_service=retrieval_service,
        llm_service=llm_service,
    )
    file_organizer_agent = FileOrganizerAgent(
        rag_agent=rag_agent,
        base_path=settings.NAS_BASE_PATH,
        llm_service=llm_service,
    )

    app.state.qdrant_client = qdrant_client
    app.state.llm_service = llm_service
    app.state.rag_agent = rag_agent
    app.state.file_organizer_agent = file_organizer_agent

    logger.info("RAG Agent Service started successfully")
    yield

    logger.info("Shutting down RAG Agent Service")
    await broker.close()
    logger.info("RAG Agent Service stopped")


app = FastAPI(
    title="RAG Agent Service",
    description="RAG retrieval and agentic file organization service",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router.router)
app.include_router(query_router.router)
app.include_router(organization_router.router)


# NATS subscriber: must run in main and use global rag_agent (set in lifespan)
@broker.subscriber("query.request")
async def handle_query_request(message: str):
    """Handle query requests from NATS."""
    try:
        req = QueryRequest.model_validate_json(message)
        if rag_agent is None:
            await broker.publish('{"error": "RAG Agent not initialized"}', subject="query.error")
            return
        response = await rag_agent.query(
            query=req.query,
            top_k=req.top_k,
            filters=req.filters,
        )
        await broker.publish(response.model_dump_json(), subject="query.response")
    except Exception as e:
        logger.error("Error handling query request: %s", e, exc_info=True)
        await broker.publish(f'{{"error": "{str(e)}"}}', subject="query.error")


</think>
Broker in app.state legen und im Organization-Router nach erfolgreicher Organisation das Event veröffentlichen. Zuvor den fehlerhaften Hook entfernen.
<｜tool▁calls▁begin｜><｜tool▁call▁begin｜>
StrReplace