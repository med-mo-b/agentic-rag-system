"""
Docling File Processor - Uses Docling for document processing and hybrid chunking
"""
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class DoclingFileProcessor:
    """Processes different file types using Docling server"""
    
    def __init__(self, docling_url: str = "http://localhost:5000"):
        """
        Initialize the Docling file processor
        
        Args:
            docling_url: URL of the Docling server
        """
        self.docling_url = docling_url
        self.client = httpx.AsyncClient(timeout=300.0)  # 5 min timeout for large docs
        
        logger.info(f"Initialized Docling file processor at {docling_url}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def process_document(
        self,
        file_path: str,
        use_hybrid_chunker: bool = True
    ) -> Dict[str, Any]:
        """
        Process a document using Docling server
        
        Args:
            file_path: Path to the file
            use_hybrid_chunker: Whether to use Docling's hybrid chunker
            
        Returns:
            Dictionary containing extracted content and chunks
        """
        path = Path(file_path)
        
        if not path.exists():
            logger.error(f"File not found: {file_path}")
            return None
        
        try:
            logger.info(f"Processing document with Docling: {file_path}")
            
            # Upload file to Docling
            with open(file_path, 'rb') as f:
                files = {'file': (path.name, f, self._get_mime_type(path.suffix))}
                params = {
                    "use_hybrid_chunker": str(use_hybrid_chunker).lower(),
                    "return_layout": "true",
                }

                response = await self.client.post(
                    f"{self.docling_url}/api/v1/convert",
                    files=files,
                    params=params
                )
                response.raise_for_status()
                
            result = response.json()
            logger.info(f"Successfully processed {file_path} with Docling")
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing document with Docling: {e}")
            raise
    
    async def extract_text_and_chunks(
        self,
        file_path: str
    ) -> tuple[str, List[Dict[str, Any]]]:
        """
        Extract full text and chunks from a document
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (full_text, chunks)
        """
        result = await self.process_document(file_path, use_hybrid_chunker=True)
        
        if not result:
            return "", []
        
        # Extract full text
        full_text = result.get('text', '')
        
        # Extract chunks from hybrid chunker
        chunks = []
        if "chunks" in result:
            for idx, chunk_data in enumerate(result["chunks"]):
                metadata = {
                    "source": file_path,
                    "chunk_index": idx,
                    "chunk_type": chunk_data.get("type", "text"),
                    "page": chunk_data.get("page"),
                    "heading": chunk_data.get("heading"),
                    **chunk_data.get("metadata", {}),
                }
                if chunk_data.get("bbox"):
                    metadata["bbox"] = chunk_data["bbox"]
                chunk = {"text": chunk_data.get("text", ""), "metadata": metadata}
                chunks.append(chunk)
        else:
            # Fallback: create single chunk from full text
            chunks = [{
                'text': full_text,
                'metadata': {
                    'source': file_path,
                    'chunk_index': 0,
                    'chunk_type': 'text'
                }
            }]
        
        logger.info(f"Extracted {len(chunks)} chunks from {file_path}")
        return full_text, chunks
    
    def _get_mime_type(self, extension: str) -> str:
        """Get MIME type for file extension"""
        mime_types = {
            '.pdf': 'application/pdf',
            '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            '.doc': 'application/msword',
            '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
            '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            '.txt': 'text/plain',
            '.md': 'text/markdown',
            '.html': 'text/html',
            '.htm': 'text/html',
        }
        return mime_types.get(extension.lower(), 'application/octet-stream')
    
    async def check_connection(self) -> bool:
        """Check if Docling server is reachable"""
        try:
            response = await self.client.get(f"{self.docling_url}/health")
            return response.status_code == 200
        except Exception as e:
            logger.error(f"Docling connection check failed: {e}")
            return False
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()