"""
File Processor - Extracts text from various file formats
"""
import logging
from pathlib import Path
from typing import Optional

from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class FileProcessor:
    """Processes different file types and extracts text"""
    
    def __init__(self):
        self.supported_extensions = {
            '.txt', '.md', '.rst', '.pdf', '.docx', '.doc',
            '.html', '.htm', '.xml', '.json', '.csv'
        }
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def extract_text(self, file_path: str) -> Optional[str]:
        """
        Extract text from a file based on its extension
        
        Args:
            file_path: Path to the file
            
        Returns:
            Extracted text content or None
        """
        path = Path(file_path)
        
        if not path.exists():
            logger.error(f"File not found: {file_path}")
            return None
        
        extension = path.suffix.lower()
        
        if extension not in self.supported_extensions:
            logger.warning(f"Unsupported file type: {extension}")
            return None
        
        try:
            if extension in ['.txt', '.md', '.rst']:
                return await self._extract_text_file(file_path)
            elif extension == '.pdf':
                return await self._extract_pdf(file_path)
            elif extension in ['.docx', '.doc']:
                return await self._extract_docx(file_path)
            elif extension in ['.html', '.htm']:
                return await self._extract_html(file_path)
            elif extension == '.json':
                return await self._extract_json(file_path)
            elif extension == '.csv':
                return await self._extract_csv(file_path)
            else:
                logger.warning(f"No extractor for extension: {extension}")
                return None
                
        except Exception as e:
            logger.error(f"Error extracting text from {file_path}: {e}")
            raise
    
    async def _extract_text_file(self, file_path: str) -> str:
        """Extract text from plain text files"""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    
    async def _extract_pdf(self, file_path: str) -> str:
        """Extract text from PDF files using pypdf"""
        try:
            from pypdf import PdfReader
            
            reader = PdfReader(file_path)
            text_parts = []
            
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text.strip():
                    text_parts.append(f"[Page {page_num + 1}]\n{text}")
            
            return "\n\n".join(text_parts)
            
        except ImportError:
            logger.error("pypdf not installed. Install with: pip install pypdf")
            return ""
        except Exception as e:
            logger.error(f"Error extracting PDF: {e}")
            raise
    
    async def _extract_docx(self, file_path: str) -> str:
        """Extract text from DOCX files"""
        try:
            from docx import Document
            
            doc = Document(file_path)
            text_parts = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)
            
            # Also extract from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            text_parts.append(cell.text)
            
            return "\n\n".join(text_parts)
            
        except ImportError:
            logger.error("python-docx not installed. Install with: pip install python-docx")
            return ""
        except Exception as e:
            logger.error(f"Error extracting DOCX: {e}")
            raise
    
    async def _extract_html(self, file_path: str) -> str:
        """Extract text from HTML files"""
        try:
            from bs4 import BeautifulSoup
            
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                soup = BeautifulSoup(f.read(), 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Get text
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)
            
            return text
            
        except ImportError:
            logger.error("beautifulsoup4 not installed. Install with: pip install beautifulsoup4")
            return ""
        except Exception as e:
            logger.error(f"Error extracting HTML: {e}")
            raise
    
    async def _extract_json(self, file_path: str) -> str:
        """Extract text from JSON files"""
        import json
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Convert JSON to formatted string
        return json.dumps(data, indent=2)
    
    async def _extract_csv(self, file_path: str) -> str:
        """Extract text from CSV files"""
        import csv
        
        text_parts = []
        with open(file_path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                text_parts.append(", ".join(row))
        
        return "\n".join(text_parts)