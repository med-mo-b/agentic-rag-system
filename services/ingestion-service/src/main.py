"""
Ingestion Service - Processes files using Docling and stores embeddings in Qdrant
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from faststream.nats import NatsBroker

from .config import settings
from .schemas import FileDetectedEvent, IngestionResponse
from .services.docling_processor import DoclingFileProcessor
from .services.embedding_service import EmbeddingService
from .services.ingestion_orchestrator import IngestionOrchestrator
from .clients.qdrant_client import QdrantClientWrapper
from .routers import ingestion as ingestion_router
from .routers import health as health_router
from .routers import chunks as chunks_router

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

broker = NatsBroker(settings.NATS_URL)
docling_processor = DoclingFileProcessor(docling_url=settings.DOCLING_URL)
embedding_service = EmbeddingService(
    embedding_url=settings.EMBEDDING_URL,
    model=settings.EMBEDDING_MODEL,
)
qdrant_client = QdrantClientWrapper(
    url=settings.QDRANT_URL,
    collection_name=settings.COLLECTION_NAME,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the application."""
    logger.info("Starting Ingestion Service")
    await broker.start()
    await qdrant_client.initialize()

    orchestrator = IngestionOrchestrator(
        docling_processor=docling_processor,
        embedding_service=embedding_service,
        qdrant_client=qdrant_client,
    )
    app.state.ingestion = orchestrator
    app.state.qdrant_client = qdrant_client
    app.state.docling_processor = docling_processor
    app.state.embedding_service = embedding_service

    if await docling_processor.check_connection():
        logger.info("Docling server connected")
    else:
        logger.warning("Docling server not reachable")

    if await embedding_service.check_connection():
        info = await embedding_service.get_info()
        logger.info("Embedding service connected: %s", info.get("model", "unknown"))
    else:
        logger.warning("Embedding service not reachable")

    logger.info("Ingestion Service started successfully")
    yield

    logger.info("Shutting down Ingestion Service")
    await broker.close()
    await docling_processor.close()
    await embedding_service.close()
    logger.info("Ingestion Service stopped")


app = FastAPI(
    title="Ingestion Service",
    description="Processes and ingests documents using Docling and stores in Qdrant",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router.router)
app.include_router(ingestion_router.router)
app.include_router(chunks_router.router)


@broker.subscriber("file.detected")
async def handle_file_detected(message: str):
    """Handle file detected events from NATS."""
    try:
        event = FileDetectedEvent.model_validate_json(message)
        logger.info("Processing file: %s", event.file_name)
        orchestrator = app.state.ingestion
        result = await orchestrator.process_file(event.absolute_path)
        await broker.publish(result.model_dump_json(), subject="file.ingested")
        logger.info(
            "Successfully processed file: %s (%d chunks)",
            event.file_name,
            result.chunks_created,
        )
    except Exception as e:
        logger.error("Error processing file event: %s", e, exc_info=True)
        file_name = "unknown"
        try:
            ev = FileDetectedEvent.model_validate_json(message)
            file_name = ev.file_name
        except Exception:
            pass
        await broker.publish(
            f'{{"error": "{str(e)}", "file": "{file_name}"}}',
            subject="file.ingestion.error",
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
