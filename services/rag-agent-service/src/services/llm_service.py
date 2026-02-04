"""
LLM Service - Handles interactions with the vLLM model
"""
import logging
from typing import List, Optional
import httpx
from langchain_community.llms import VLLMOpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import settings

logger = logging.getLogger(__name__)


class LLMService:
    """Service for LLM interactions via vLLM"""
    
    def __init__(self, vllm_url: str):
        """
        Initialize the LLM service
        
        Args:
            vllm_url: URL of the vLLM server
        """
        self.vllm_url = vllm_url
        self.client = httpx.AsyncClient(timeout=120.0)
        self.model_name = "Qwen/Qwen2.5-7B-Instruct-AWQ"
        
        logger.info(f"LLM Service initialized with vLLM at {vllm_url}")
    
    def get_langchain_llm(self):
        """Get a LangChain-compatible LLM instance"""
        return VLLMOpenAI(
            openai_api_key="EMPTY",
            openai_api_base=self.vllm_url,
            model_name=self.model_name,
            temperature=settings.TEMPERATURE,
            max_tokens=settings.MAX_TOKENS
        )
    
    @retry(
        stop=stop_after_attempt(settings.MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True
    )
    async def generate(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate text completion
        
        Args:
            prompt: The input prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Returns:
            Generated text
        """
        try:
            response = await self.client.post(
                f"{self.vllm_url}/completions",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "temperature": temperature or settings.TEMPERATURE,
                    "max_tokens": max_tokens or settings.MAX_TOKENS,
                    "stream": False
                }
            )
            response.raise_for_status()
            
            result = response.json()
            generated_text = result['choices'][0]['text']
            
            return generated_text.strip()
            
        except Exception as e:
            logger.error(f"Error generating text: {e}")
            raise
    
    async def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for text
        
        Note: This is a simplified implementation. For production,
        use a dedicated embedding model or service.
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        import hashlib
        import numpy as np
        
        # Placeholder implementation
        # In production, use actual embeddings from the model or a dedicated service
        hash_obj = hashlib.sha256(text.encode())
        hash_bytes = hash_obj.digest()
        
        np.random.seed(int.from_bytes(hash_bytes[:4], byteorder='big') % (2**32))
        embedding = np.random.randn(4096)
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