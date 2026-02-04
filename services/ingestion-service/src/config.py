"""
Configuration for Ingestion Service
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service configuration"""
    NATS_URL: str = "nats://localhost:4222"
    QDRANT_URL: str = "http://localhost:6333"
    DOCLING_URL: str = "http://localhost:5000"
    EMBEDDING_URL: str = "http://localhost:8004"
    COLLECTION_NAME: str = "documents"
    LOG_LEVEL: str = "INFO"
    VECTOR_SIZE: int = 384  # bge-small-en-v1.5 dimension
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()