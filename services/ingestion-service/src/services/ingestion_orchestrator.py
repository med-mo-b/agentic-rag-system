"""
Ingestion orchestrator - Runs the full pipeline: Docling -> Embeddings -> Qdrant.
"""
import logging
from typing import TYPE_CHECKING

from ..schemas import DocumentChunk, IngestionResponse

if TYPE_CHECKING:
    from ..clients.qdrant_client import QdrantClientWrapper
    from .docling_processor import DoclingFileProcessor
    from .embedding_service import EmbeddingService

logger = logging.getLogger(__name__)


class IngestionOrchestrator:
    """Orchestrates file ingestion: Docling extraction, embedding, Qdrant upsert."""

    def __init__(
        self,
        docling_processor: "DoclingFileProcessor",
        embedding_service: "EmbeddingService",
        qdrant_client: "QdrantClientWrapper",
    ):
        self.docling_processor = docling_processor
        self.embedding_service = embedding_service
        self.qdrant_client = qdrant_client

    async def process_file(self, file_path: str) -> IngestionResponse:
        """
        Process a single file through the ingestion pipeline.

        Returns:
            IngestionResponse with chunks_created and success/error.
        """
        try:
            logger.debug("Processing with Docling: %s", file_path)
            full_text, chunks_data = await self.docling_processor.extract_text_and_chunks(
                file_path
            )

            if not chunks_data:
                raise ValueError(f"No chunks created from {file_path}")

            chunks = [
                DocumentChunk(
                    text=chunk["text"],
                    metadata=chunk["metadata"],
                    chunk_id=f"{file_path}-chunk-{chunk['metadata']['chunk_index']}",
                )
                for chunk in chunks_data
            ]

            logger.debug("Generating embeddings for %d chunks", len(chunks))
            chunk_texts = [chunk.text for chunk in chunks]
            embeddings = await self.embedding_service.generate_embeddings(chunk_texts)

            if len(embeddings) != len(chunks):
                raise ValueError(
                    f"Embedding count mismatch: {len(embeddings)} != {len(chunks)}"
                )

            logger.debug("Storing %d chunks in Qdrant", len(chunks))
            point_ids = await self.qdrant_client.upsert_documents(chunks, embeddings)

            return IngestionResponse(
                file_path=file_path,
                chunks_created=len(chunks),
                success=True,
                point_ids=point_ids,
            )
        except Exception as e:
            logger.error("Error processing file %s: %s", file_path, e, exc_info=True)
            return IngestionResponse(
                file_path=file_path,
                chunks_created=0,
                success=False,
                error=str(e),
            )
