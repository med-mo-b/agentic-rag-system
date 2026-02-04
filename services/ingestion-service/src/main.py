"""
Ingestion Service - Processes files using Docling and stores embeddings in Qdrant
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from faststream.nats import NatsBroker

from .config import settings
from .schemas import FileDetectedEvent, IngestionRequest, IngestionResponse, DocumentChunk
from .services.docling_processor import DoclingFileProcessor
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
docling_processor = DoclingFileProcessor(docling_url=settings.DOCLING_URL)
embedding_service = EmbeddingService(embedding_url=settings.EMBEDDING_URL)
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
    
    # Check connections
    if await docling_processor.check_connection():
        logger.info("✓ Docling server connected")
    else:
        logger.warning("✗ Docling server not reachable")
    
    if await embedding_service.check_connection():
        embedding_info = await embedding_service.get_info()
        logger.info(f"✓ Embedding service connected: {embedding_info.get('model', 'unknown')}")
    else:
        logger.warning("✗ Embedding service not reachable")
    
    logger.info("Ingestion Service started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down Ingestion Service")
    await broker.close()
    await docling_processor.close()
    await embedding_service.close()
    logger.info("Ingestion Service stopped")


app = FastAPI(
    title="Ingestion Service",
    description="Processes and ingests documents using Docling and stores in Qdrant",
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
            f'{{"error": "{str(e)}", "file": "{event.file_name if "event" in locals() else "unknown"}"}}',
            subject="file.ingestion.error"
        )


async def process_file(file_path: str) -> IngestionResponse:
    """Process a single file through the ingestion pipeline"""
    try:
        # Step 1: Process with Docling (extraction + hybrid chunking)
        logger.debug(f"Processing with Docling: {file_path}")
        full_text, chunks_data = await docling_processor.extract_text_and_chunks(file_path)
        
        if not chunks_data:
            raise ValueError(f"No chunks created from {file_path}")
        
        # Step 2: Convert to DocumentChunk objects
        chunks = [
            DocumentChunk(
                text=chunk['text'],
                metadata=chunk['metadata'],
                chunk_id=f"{file_path}-chunk-{chunk['metadata']['chunk_index']}"
            )
            for chunk in chunks_data
        ]
        
        # Step 3: Generate embeddings
        logger.debug(f"Generating embeddings for {len(chunks)} chunks")
        chunk_texts = [chunk.text for chunk in chunks]
        embeddings = await embedding_service.generate_embeddings(chunk_texts)
        
        if len(embeddings) != len(chunks):
            raise ValueError(f"Embedding count mismatch: {len(embeddings)} != {len(chunks)}")
        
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
        "docling_connected": await docling_processor.check_connection(),
        "embedding_connected": await embedding_service.check_connection()
    }


@app.get("/stats")
async def get_stats():
    """Get ingestion statistics"""
    stats = await qdrant_client.get_collection_stats()
    embedding_info = await embedding_service.get_info()
    
    return {
        "qdrant": stats,
        "embedding_model": embedding_info
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)