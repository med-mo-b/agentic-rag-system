"""
Embedding Service - Generates embeddings using vLLM
"""
import logging
from typing import List
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generates embeddings using vLLM's OpenAI-compatible API"""
    
    def __init__(self, vllm_url: str):
        """
        Initialize the embedding service
        
        Args:
            vllm_url: URL of the vLLM server
        """
        self.vllm_url = vllm_url
        self.client = httpx.AsyncClient(timeout=120.0)
        logger.info(f"Initialized embedding service with vLLM at {vllm_url}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True
    )
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of texts
        
        Args:
            texts: List of text strings to embed
            
        Returns:
            List of embedding vectors
        """
        if not texts:
            return []
        
        try:
            # For vLLM, we'll use the model's last hidden state as embeddings
            # This is a simple approach - you might want to use a dedicated embedding model
            embeddings = []
            
            for text in texts:
                embedding = await self._generate_single_embedding(text)
                embeddings.append(embedding)
            
            logger.info(f"Generated {len(embeddings)} embeddings")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error generating embeddings: {e}")
            raise
    
    async def _generate_single_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text using vLLM
        
        Note: This is a simplified approach. For production, consider using
        a dedicated embedding model or the vLLM embeddings endpoint if available.
        """
        try:
            # Use the completions endpoint with a special prompt to get embeddings
            # This is a workaround - ideally use a dedicated embedding endpoint
            response = await self.client.post(
                f"{self.vllm_url}/completions",
                json={
                    "model": "Qwen/Qwen2.5-7B-Instruct-AWQ",
                    "prompt": f"Represent this text for retrieval: {text[:1000]}",  # Truncate long texts
                    "max_tokens": 1,
                    "echo": False,
                    "logprobs": 1
                }
            )
            response.raise_for_status()
            
            # For a real implementation, you'd extract embeddings from the model
            # Here we'll create a simple hash-based embedding as a placeholder
            # In production, use the model's actual embedding layer or a dedicated embedding model
            
            # Placeholder: Create a deterministic embedding based on text
            embedding = self._create_placeholder_embedding(text)
            return embedding
            
        except Exception as e:
            logger.error(f"Error generating single embedding: {e}")
            raise
    
    def _create_placeholder_embedding(self, text: str, dim: int = 4096) -> List[float]:
        """
        Create a placeholder embedding (for demonstration)
        
        In production, replace this with actual model embeddings:
        - Use sentence-transformers
        - Use OpenAI embeddings API
        - Use vLLM's embedding endpoint
        - Use a dedicated embedding service
        """
        import hashlib
        import numpy as np
        
        # Create a deterministic hash-based embedding
        hash_obj = hashlib.sha256(text.encode())
        hash_bytes = hash_obj.digest()
        
        # Use the hash to seed a random generator for reproducibility
        np.random.seed(int.from_bytes(hash_bytes[:4], byteorder='big') % (2**32))
        
        # Generate a random vector and normalize it
        embedding = np.random.randn(dim)
        embedding = embedding / np.linalg.norm(embedding)
        
        return embedding.tolist()
    
    async def check_connection(self) -> bool:
        """Check if vLLM server is reachable"""
        try:
            response = await self.client.get(f"{self.vllm_url.replace('/v1', '')}/health")
            return response.status_code == 200
        except Exception as e:
            logger.error(f"vLLM connection check failed: {e}")
            return False
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()