"""
Schemas for RAG Agent Service
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    """Request to query the RAG system"""
    query: str = Field(..., description="The query text")
    top_k: int = Field(default=5, description="Number of documents to retrieve")
    filters: Optional[Dict[str, Any]] = Field(default=None, description="Optional filters")
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "What are the main findings in the Q3 report?",
                "top_k": 5,
                "filters": None
            }
        }


class RetrievedDocument(BaseModel):
    """A retrieved document with score"""
    text: str
    score: float
    metadata: Dict[str, Any]
    source: str


class QueryResponse(BaseModel):
    """Response from a RAG query"""
    query: str
    answer: str
    retrieved_documents: List[RetrievedDocument]
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "What are the main findings?",
                "answer": "The main findings include...",
                "retrieved_documents": [
                    {
                        "text": "Sample text from document",
                        "score": 0.95,
                        "metadata": {"source": "report.pdf"},
                        "source": "/data/nas/report.pdf"
                    }
                ],
                "confidence": 0.85
            }
        }


class FileOrganizationRequest(BaseModel):
    """Request to organize files"""
    source_path: str = Field(..., description="Path to source directory")
    strategy: str = Field(
        default="content-based",
        description="Organization strategy: content-based, date-based, type-based"
    )
    dry_run: bool = Field(default=True, description="If True, only simulate the organization")
    
    class Config:
        json_schema_extra = {
            "example": {
                "source_path": "/data/nas/unsorted",
                "strategy": "content-based",
                "dry_run": True
            }
        }


class FileOperation(BaseModel):
    """A file operation to be performed"""
    source: str
    destination: str
    operation: str = Field(description="move, copy, or delete")
    reason: str = Field(description="Explanation for this operation")


class FileOrganizationResponse(BaseModel):
    """Response from file organization"""
    source_path: str
    strategy: str
    operations: List[FileOperation]
    total_files: int
    dry_run: bool
    success: bool
    error: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "source_path": "/data/nas/unsorted",
                "strategy": "content-based",
                "operations": [
                    {
                        "source": "/data/nas/unsorted/report.pdf",
                        "destination": "/data/nas/reports/q3_report.pdf",
                        "operation": "move",
                        "reason": "Document contains Q3 financial data"
                    }
                ],
                "total_files": 1,
                "dry_run": True,
                "success": True,
                "error": None
            }
        }