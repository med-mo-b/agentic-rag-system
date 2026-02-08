"""
Qdrant Client Wrapper - Manages vector database operations
"""
import logging
from typing import List, Optional
from uuid import uuid4

from qdrant_client import QdrantClient, models
from tenacity import retry, stop_after_attempt, wait_exponential

from ..schemas import DocumentChunk
from ..config import settings

logger = logging.getLogger(__name__)


class QdrantClientWrapper:
    """Wrapper for Qdrant vector database operations"""
    
    def __init__(self, url: str, collection_name: str):
        """
        Initialize Qdrant client
        
        Args:
            url: Qdrant server URL
            collection_name: Name of the collection to use
        """
        self.url = url
        self.collection_name = collection_name
        self.client = QdrantClient(url=url)
        self.vector_size = settings.VECTOR_SIZE
        
        logger.info(f"Initialized Qdrant client for collection: {collection_name}")
    
    async def initialize(self):
        """Initialize the collection if it doesn't exist"""
        try:
            # Check if collection exists
            collections = self.client.get_collections().collections
            collection_exists = any(
                col.name == self.collection_name for col in collections
            )
            
            if not collection_exists:
                logger.info(f"Creating collection: {self.collection_name}")
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=self.vector_size,
                        distance=models.Distance.COSINE
                    ),
                    optimizers_config=models.OptimizersConfigDiff(
                        indexing_threshold=10000
                    )
                )
                logger.info(f"Collection {self.collection_name} created successfully")
            else:
                logger.info(f"Collection {self.collection_name} already exists")
                
        except Exception as e:
            logger.error(f"Error initializing collection: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def upsert_documents(
        self,
        chunks: List[DocumentChunk],
        embeddings: List[List[float]]
    ) -> List[str]:
        """
        Upsert document chunks with their embeddings into Qdrant
        
        Args:
            chunks: List of document chunks
            embeddings: List of embedding vectors
            
        Returns:
            List of point IDs
        """
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks must match number of embeddings")
        
        if not chunks:
            return []
        
        try:
            points = []
            point_ids = []
            
            for chunk, embedding in zip(chunks, embeddings):
                point_id = str(uuid4())
                point_ids.append(point_id)
                
                point = models.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload={
                        "text": chunk.text,
                        "metadata": chunk.metadata,
                        "chunk_id": chunk.chunk_id
                    }
                )
                points.append(point)
            
            # Upsert in batches
            batch_size = 100
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=batch
                )
            
            logger.info(f"Upserted {len(points)} points to Qdrant")
            return point_ids
            
        except Exception as e:
            logger.error(f"Error upserting documents: {e}")
            raise
    
    async def search(
        self,
        query_vector: List[float],
        limit: int = 5,
        filter_conditions: Optional[dict] = None
    ) -> List[models.ScoredPoint]:
        """
        Search for similar documents
        
        Args:
            query_vector: Query embedding vector
            limit: Maximum number of results
            filter_conditions: Optional filter conditions
            
        Returns:
            List of scored points
        """
        try:
            results = self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=limit,
                query_filter=filter_conditions
            )
            
            logger.info(f"Search returned {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Error searching documents: {e}")
            raise
    
    async def delete_by_source(self, source: str) -> bool:
        """
        Delete all chunks from a specific source
        
        Args:
            source: Source file path
            
        Returns:
            True if successful
        """
        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=models.FilterSelector(
                    filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="metadata.source",
                                match=models.MatchValue(value=source)
                            )
                        ]
                    )
                )
            )
            
            logger.info(f"Deleted chunks from source: {source}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting chunks: {e}")
            raise
    
    async def get_chunks_by_source(self, source: str) -> List[dict]:
        """
        Retrieve all chunks for a given source path (for chunk preview).
        Returns list of {id, text, metadata} including page and bbox if present.
        """
        try:
            results, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="metadata.source", match=models.MatchValue(value=source)
                        )
                    ]
                ),
                limit=10000,
                with_payload=True,
                with_vectors=False,
            )
            return [
                {
                    "id": str(p.id),
                    "text": (p.payload or {}).get("text", ""),
                    "metadata": (p.payload or {}).get("metadata", {}),
                    "page": ((p.payload or {}).get("metadata") or {}).get("page"),
                    "bbox": ((p.payload or {}).get("metadata") or {}).get("bbox"),
                }
                for p in results
            ]
        except Exception as e:
            logger.error("Error getting chunks by source: %s", e)
            raise

    async def get_collection_stats(self) -> dict:
        """Get collection statistics"""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "collection_name": self.collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status
            }
        except Exception as e:
            logger.error(f"Error getting collection stats: {e}")
            return {"error": str(e)}
    
    async def check_connection(self) -> bool:
        """Check if Qdrant is reachable"""
        try:
            self.client.get_collections()
            return True
        except Exception as e:
            logger.error(f"Qdrant connection check failed: {e}")
            return False