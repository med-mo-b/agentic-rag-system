"""
Qdrant Client Wrapper for RAG Agent Service
"""
import logging
from typing import List, Optional
from qdrant_client import QdrantClient, models
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class QdrantClientWrapper:
    """Wrapper for Qdrant vector database operations"""
    
    def __init__(self, url: str, collection_name: str):
        self.url = url
        self.collection_name = collection_name
        self.client = QdrantClient(url=url)
        logger.info(f"Initialized Qdrant client for collection: {collection_name}")
    
    async def initialize(self):
        """Check if collection exists"""
        try:
            collections = self.client.get_collections().collections
            collection_exists = any(col.name == self.collection_name for col in collections)
            
            if not collection_exists:
                logger.warning(f"Collection {self.collection_name} does not exist")
            else:
                logger.info(f"Collection {self.collection_name} is available")
        except Exception as e:
            logger.error(f"Error checking collection: {e}")
            raise
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def search(
        self,
        query_vector: List[float],
        limit: int = 5,
        filter_conditions: Optional[dict] = None
    ) -> List[models.ScoredPoint]:
        """Search for similar documents"""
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