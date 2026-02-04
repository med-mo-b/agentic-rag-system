"""
Configuration for RAG Agent Service
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service configuration"""
    NATS_URL: str = "nats://localhost:4222"
    QDRANT_URL: str = "http://localhost:6333"
    VLLM_URL: str = "http://localhost:8000/v1"
    COLLECTION_NAME: str = "documents"
    NAS_BASE_PATH: str = "/data/nas"
    MAX_RETRIES: int = 3
    LOG_LEVEL: str = "INFO"
    TEMPERATURE: float = 0.7
    MAX_TOKENS: int = 2048
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()