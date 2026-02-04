"""
Ingestion Service - Processes files, chunks them, and stores embeddings in Qdrant
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from faststream.nats import NatsBroker

from .config import settings
from .schemas import FileDetectedEvent, IngestionRequest, IngestionResponse
from .services.file_processor import FileProcessor
from .services.chunking_service import ChunkingService
from .services.embedding_service import EmbeddingService
from .clients.qdrant_client import QdrantClientWrapper

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize components
broker = NatsBroker(settings.NATS_URL)
file_processor = FileProcessor()
chunking_service = ChunkingService(
    chunk_size=settings.CHUNK_SIZE,
    chunk_overlap=settings.CHUNK_OVERLAP
)
embedding_service = EmbeddingService(vllm_url=settings.VLLM_URL)
qdrant_client = QdrantClientWrapper(
    url=settings.QDRANT_URL,
    collection_name=settings.COLLECTION_NAME
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for the application"""
    # Startup
    logger.info("Starting Ingestion Service")
    await broker.start()
    await qdrant_client.initialize()
    logger.info("Ingestion Service started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Ingestion Service")
    await broker.close()
    logger.info("Ingestion Service stopped")


app = FastAPI(
    title="Ingestion Service",
    description="Processes and ingests documents into the RAG system",
    version="0.1.0",
    lifespan=lifespan
)


@broker.subscriber("file.detected")
async def handle_file_detected(message: str):
    """Handle file detected events from NATS"""
    try:
        event = FileDetectedEvent.model_validate_json(message)
        logger.info(f"Processing file: {event.file_name}")
        
        # Process the file
        result = await process_file(event.absolute_path)
        
        # Publish completion event
        await broker.publish(
            result.model_dump_json(),
            subject="file.ingested"
        )
        
        logger.info(f"Successfully processed file: {event.file_name} ({result.chunks_created} chunks)")
        
    except Exception as e:
        logger.error(f"Error processing file event: {e}", exc_info=True)
        # Publish error event
        await broker.publish(
            f'{{"error": "{str(e)}", "file": "{event.file_name}"}}',
            subject="file.ingestion.error"
        )


async def process_file(file_path: str) -> IngestionResponse:
    """Process a single file through the ingestion pipeline"""
    try:
        # Step 1: Extract text from file
        logger.debug(f"Extracting text from: {file_path}")
        text_content = await file_processor.extract_text(file_path)
        
        if not text_content:
            raise ValueError(f"No text content extracted from {file_path}")
        
        # Step 2: Chunk the text
        logger.debug(f"Chunking text from: {file_path}")
        chunks = chunking_service.chunk_text(text_content, metadata={"source": file_path})
        
        if not chunks:
            raise ValueError(f"No chunks created from {file_path}")
        
        # Step 3: Generate embeddings
        logger.debug(f"Generating embeddings for {len(chunks)} chunks")
        embeddings = await embedding_service.generate_embeddings(
            [chunk.text for chunk in chunks]
        )
        
        # Step 4: Store in Qdrant
        logger.debug(f"Storing {len(chunks)} chunks in Qdrant")
        point_ids = await qdrant_client.upsert_documents(chunks, embeddings)
        
        return IngestionResponse(
            file_path=file_path,
            chunks_created=len(chunks),
            success=True,
            point_ids=point_ids
        )
        
    except Exception as e:
        logger.error(f"Error processing file {file_path}: {e}", exc_info=True)
        return IngestionResponse(
            file_path=file_path,
            chunks_created=0,
            success=False,
            error=str(e)
        )


@app.post("/ingest", response_model=IngestionResponse)
async def ingest_file(request: IngestionRequest):
    """
    Manually trigger ingestion of a file
    
    This endpoint allows manual triggering of file ingestion outside of
    the automatic file monitoring system.
    """
    try:
        result = await process_file(request.file_path)
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error)
        
        return result
        
    except Exception as e:
        logger.error(f"Error in manual ingestion: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "ingestion-service",
        "qdrant_connected": await qdrant_client.check_connection(),
        "vllm_connected": await embedding_service.check_connection()
    }


@app.get("/stats")
async def get_stats():
    """Get ingestion statistics"""
    return await qdrant_client.get_collection_stats()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)