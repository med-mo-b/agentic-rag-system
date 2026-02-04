"""
Configuration for File Monitor Service
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service configuration"""
    NATS_URL: str = "nats://localhost:4222"
    WATCH_PATH: str = "/data/nas"
    POLL_INTERVAL: int = 60
    LOG_LEVEL: str = "INFO"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()