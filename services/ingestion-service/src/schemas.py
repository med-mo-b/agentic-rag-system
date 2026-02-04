"""
Schemas for Ingestion Service
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class FileDetectedEvent(BaseModel):
    """Event received when a file is detected"""
    file_path: str
    absolute_path: str
    file_name: str
    file_size: int
    file_extension: str
    event_type: str
    timestamp: datetime


class IngestionRequest(BaseModel):
    """Request to ingest a file"""
    file_path: str = Field(..., description="Path to the file to ingest")
    
    class Config:
        json_schema_extra = {
            "example": {
                "file_path": "/data/nas/documents/report.pdf"
            }
        }


class IngestionResponse(BaseModel):
    """Response from file ingestion"""
    file_path: str
    chunks_created: int
    success: bool
    error: Optional[str] = None
    point_ids: Optional[List[str]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "file_path": "/data/nas/documents/report.pdf",
                "chunks_created": 15,
                "success": True,
                "error": None,
                "point_ids": ["uuid-1", "uuid-2"]
            }
        }


class DocumentChunk(BaseModel):
    """A chunk of a document with metadata"""
    text: str = Field(..., description="The text content of the chunk")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Metadata about the chunk")
    chunk_id: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "This is a sample chunk of text from a document.",
                "metadata": {
                    "source": "/data/nas/documents/report.pdf",
                    "chunk_index": 0,
                    "page": 1
                },
                "chunk_id": "doc-1-chunk-0"
            }
        }