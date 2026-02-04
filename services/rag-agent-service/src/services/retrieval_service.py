"""
Retrieval Service - Handles document retrieval from Qdrant
"""
import logging
from typing import List, Dict, Any, Optional

from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class RetrievalService:
    """Service for retrieving relevant documents from the vector database"""
    
    def __init__(self, qdrant_client, llm_service):
        """
        Initialize the retrieval service
        
        Args:
            qdrant_client: Qdrant client wrapper
            llm_service: LLM service for generating query embeddings
        """
        self.qdrant_client = qdrant_client
        self.llm_service = llm_service
        
        logger.info("Retrieval Service initialized")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant documents for a query
        
        Args:
            query: The search query
            top_k: Number of documents to retrieve
            filters: Optional filters for retrieval
            
        Returns:
            List of retrieved documents with scores and metadata
        """
        try:
            logger.info(f"Retrieving documents for query: {query[:50]}...")
            
            # Generate query embedding
            query_embedding = await self.llm_service.generate_embedding(query)
            
            # Search in Qdrant
            results = await self.qdrant_client.search(
                query_vector=query_embedding,
                limit=top_k,
                filter_conditions=filters
            )
            
            # Format results
            documents = []
            for result in results:
                doc = {
                    'text': result.payload['text'],
                    'score': result.score,
                    'metadata': result.payload.get('metadata', {}),
                    'id': result.id
                }
                documents.append(doc)
            
            logger.info(f"Retrieved {len(documents)} documents")
            return documents
            
        except Exception as e:
            logger.error(f"Error retrieving documents: {e}", exc_info=True)
            raise