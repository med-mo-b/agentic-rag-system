"""
Configuration for Ingestion Service
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service configuration"""
    NATS_URL: str = "nats://localhost:4222"
    QDRANT_URL: str = "http://localhost:6333"
    VLLM_URL: str = "http://localhost:8000/v1"
    COLLECTION_NAME: str = "documents"
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    LOG_LEVEL: str = "INFO"
    VECTOR_SIZE: int = 4096  # Qwen2.5-7B embedding size
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()