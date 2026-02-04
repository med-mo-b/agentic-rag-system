"""
Schemas for File Monitor Service
"""
from datetime import datetime
from pydantic import BaseModel, Field


class FileDetectedEvent(BaseModel):
    """Event published when a file is detected"""
    file_path: str = Field(..., description="Relative path to the file")
    absolute_path: str = Field(..., description="Absolute path to the file")
    file_name: str = Field(..., description="Name of the file")
    file_size: int = Field(..., description="Size of the file in bytes")
    file_extension: str = Field(..., description="File extension")
    event_type: str = Field(..., description="Type of event: created, modified, existing")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="Event timestamp")
    
    class Config:
        json_schema_extra = {
            "example": {
                "file_path": "documents/report.pdf",
                "absolute_path": "/data/nas/documents/report.pdf",
                "file_name": "report.pdf",
                "file_size": 1024000,
                "file_extension": ".pdf",
                "event_type": "created",
                "timestamp": "2024-01-01T12:00:00"
            }
        }