"""
Chunking Service - Splits text into manageable chunks
"""
import logging
import hashlib
from typing import List, Dict, Any
from langchain.text_splitter import RecursiveCharacterTextSplitter

from ..schemas import DocumentChunk

logger = logging.getLogger(__name__)


class ChunkingService:
    """Handles text chunking for document processing"""
    
    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50):
        """
        Initialize the chunking service
        
        Args:
            chunk_size: Maximum size of each chunk in characters
            chunk_overlap: Number of overlapping characters between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        logger.info(f"Initialized chunking service with size={chunk_size}, overlap={chunk_overlap}")
    
    def chunk_text(
        self,
        text: str,
        metadata: Dict[str, Any] = None
    ) -> List[DocumentChunk]:
        """
        Split text into chunks with metadata
        
        Args:
            text: The text to chunk
            metadata: Optional metadata to attach to each chunk
            
        Returns:
            List of DocumentChunk objects
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for chunking")
            return []
        
        metadata = metadata or {}
        
        try:
            # Split the text
            text_chunks = self.text_splitter.split_text(text)
            
            logger.info(f"Created {len(text_chunks)} chunks from text")
            
            # Create DocumentChunk objects with metadata
            chunks = []
            for idx, chunk_text in enumerate(text_chunks):
                chunk_metadata = {
                    **metadata,
                    "chunk_index": idx,
                    "total_chunks": len(text_chunks),
                    "chunk_size": len(chunk_text)
                }
                
                # Generate a unique chunk ID
                chunk_id = self._generate_chunk_id(
                    metadata.get("source", "unknown"),
                    idx
                )
                
                chunk = DocumentChunk(
                    text=chunk_text,
                    metadata=chunk_metadata,
                    chunk_id=chunk_id
                )
                chunks.append(chunk)
            
            return chunks
            
        except Exception as e:
            logger.error(f"Error chunking text: {e}")
            raise
    
    def _generate_chunk_id(self, source: str, index: int) -> str:
        """
        Generate a unique ID for a chunk
        
        Args:
            source: Source document path
            index: Chunk index
            
        Returns:
            Unique chunk ID
        """
        # Create a hash of the source path
        source_hash = hashlib.md5(source.encode()).hexdigest()[:8]
        return f"{source_hash}-chunk-{index}"
    
    def estimate_chunks(self, text: str) -> int:
        """
        Estimate the number of chunks that will be created
        
        Args:
            text: The text to estimate
            
        Returns:
            Estimated number of chunks
        """
        if not text:
            return 0
        
        # Rough estimation
        text_length = len(text)
        effective_chunk_size = self.chunk_size - self.chunk_overlap
        return max(1, (text_length + effective_chunk_size - 1) // effective_chunk_size)