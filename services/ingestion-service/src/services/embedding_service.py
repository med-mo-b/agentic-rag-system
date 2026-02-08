"""
Embedding Service - Generates embeddings via vLLM OpenAI-compatible /v1/embeddings API
"""
import logging
from typing import List
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generates embeddings using vLLM's OpenAI-compatible /v1/embeddings endpoint."""

    def __init__(self, embedding_url: str, model: str = "intfloat/e5-mistral-7b-instruct"):
        """
        Initialize the embedding service.

        Args:
            embedding_url: Base URL of the embedding service (e.g. http://embedding-service:8000).
            model: Model name used for embeddings (must match vLLM --model).
        """
        self.embedding_url = embedding_url.rstrip("/")
        self.model = model
        self.client = httpx.AsyncClient(timeout=120.0)
        logger.info(
            "Initialized embedding service at %s with model %s",
            self.embedding_url,
            self.model,
        )

    def _embeddings_url(self) -> str:
        """Return the full /v1/embeddings URL."""
        base = self.embedding_url
        if base.endswith("/v1"):
            return f"{base}/embeddings"
        return f"{base}/v1/embeddings"

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a list of texts using POST /v1/embeddings.

        Args:
            texts: List of text strings to embed.

        Returns:
            List of embedding vectors (same order as input).
        """
        if not texts:
            return []

        url = self._embeddings_url()
        payload = {"model": self.model, "input": texts}

        try:
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()

            # OpenAI format: data[].embedding, optionally data[].index
            embeddings_list = data.get("data", [])
            if not embeddings_list:
                raise ValueError("Embedding response contained no 'data' entries")

            # Preserve order by index if present, otherwise assume list order
            by_index = {item.get("index", i): item["embedding"] for i, item in enumerate(embeddings_list)}
            embeddings = [by_index[i] for i in range(len(texts))]
            logger.info("Generated %d embeddings", len(embeddings))
            return embeddings
        except Exception as e:
            logger.error("Error generating embeddings: %s", e)
            raise

    async def get_info(self) -> dict:
        """Return model info for /stats (e.g. model name)."""
        return {"model": self.model}

    async def check_connection(self) -> bool:
        """Check if the embedding service is reachable."""
        try:
            health_url = self.embedding_url.replace("/v1", "").rstrip("/") + "/health"
            response = await self.client.get(health_url)
            return response.status_code == 200
        except Exception as e:
            logger.debug("Embedding service connection check failed: %s", e)
            return False

    async def close(self) -> None:
        """Close the HTTP client."""
        await self.client.aclose()
