"""
File Organizer Agent - Organizes files based on content analysis using RAG
"""
import logging
import os
import shutil
from pathlib import Path
from typing import List, Dict, Any

from tenacity import retry, stop_after_attempt, wait_exponential

from ..schemas import FileOrganizationResponse, FileOperation
from .rag_agent import RAGAgent

logger = logging.getLogger(__name__)


class FileOrganizerAgent:
    """Agent for organizing files based on content analysis"""
    
    def __init__(self, rag_agent: RAGAgent, base_path: str):
        """
        Initialize the File Organizer Agent
        
        Args:
            rag_agent: RAG agent for content analysis
            base_path: Base path for file operations
        """
        self.rag_agent = rag_agent
        self.base_path = Path(base_path)
        
        logger.info(f"File Organizer Agent initialized with base path: {base_path}")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def organize_files(
        self,
        source_path: str,
        strategy: str = "content-based",
        dry_run: bool = True
    ) -> FileOrganizationResponse:
        """
        Organize files in a directory based on the specified strategy
        
        Args:
            source_path: Path to the source directory
            strategy: Organization strategy (content-based, date-based, type-based)
            dry_run: If True, only simulate the organization
            
        Returns:
            FileOrganizationResponse with operations performed
        """
        try:
            source = Path(source_path)
            
            if not source.exists():
                raise ValueError(f"Source path does not exist: {source_path}")
            
            if not source.is_dir():
                raise ValueError(f"Source path is not a directory: {source_path}")
            
            logger.info(f"Organizing files in {source_path} using {strategy} strategy")
            
            # Get list of files
            files = self._get_files(source)
            
            if not files:
                logger.warning(f"No files found in {source_path}")
                return FileOrganizationResponse(
                    source_path=source_path,
                    strategy=strategy,
                    operations=[],
                    total_files=0,
                    dry_run=dry_run,
                    success=True
                )
            
            # Determine operations based on strategy
            if strategy == "content-based":
                operations = await self._organize_by_content(files)
            elif strategy == "date-based":
                operations = self._organize_by_date(files)
            elif strategy == "type-based":
                operations = self._organize_by_type(files)
            else:
                raise ValueError(f"Unknown strategy: {strategy}")
            
            # Execute operations if not dry run
            if not dry_run:
                self._execute_operations(operations)
            
            return FileOrganizationResponse(
                source_path=source_path,
                strategy=strategy,
                operations=operations,
                total_files=len(files),
                dry_run=dry_run,
                success=True
            )
            
        except Exception as e:
            logger.error(f"Error organizing files: {e}", exc_info=True)
            return FileOrganizationResponse(
                source_path=source_path,
                strategy=strategy,
                operations=[],
                total_files=0,
                dry_run=dry_run,
                success=False,
                error=str(e)
            )
    
    def _get_files(self, directory: Path) -> List[Path]:
        """Get all files in a directory (non-recursive)"""
        files = []
        for item in directory.iterdir():
            if item.is_file() and not item.name.startswith('.'):
                files.append(item)
        return files
    
    async def _organize_by_content(self, files: List[Path]) -> List[FileOperation]:
        """Organize files based on content analysis using RAG"""
        operations = []
        
        for file_path in files:
            try:
                # Analyze file content using RAG
                query = f"What is the main topic and category of the file: {file_path.name}?"
                response = await self.rag_agent.query(query, top_k=1)
                
                # Determine destination based on analysis
                category = self._extract_category(response.answer)
                destination = self._get_destination_path(file_path, category)
                
                operation = FileOperation(
                    source=str(file_path),
                    destination=str(destination),
                    operation="move",
                    reason=response.answer[:200]  # Truncate reason
                )
                operations.append(operation)
                
            except Exception as e:
                logger.error(f"Error analyzing file {file_path}: {e}")
                continue
        
        return operations
    
    def _organize_by_date(self, files: List[Path]) -> List[FileOperation]:
        """Organize files by modification date"""
        operations = []
        
        for file_path in files:
            try:
                # Get file modification time
                mtime = os.path.getmtime(file_path)
                from datetime import datetime
                date = datetime.fromtimestamp(mtime)
                
                # Create destination path based on date
                year_month = date.strftime("%Y-%m")
                destination = self.base_path / "organized" / year_month / file_path.name
                
                operation = FileOperation(
                    source=str(file_path),
                    destination=str(destination),
                    operation="move",
                    reason=f"File modified in {year_month}"
                )
                operations.append(operation)
                
            except Exception as e:
                logger.error(f"Error processing file {file_path}: {e}")
                continue
        
        return operations
    
    def _organize_by_type(self, files: List[Path]) -> List[FileOperation]:
        """Organize files by file type/extension"""
        operations = []
        
        for file_path in files:
            try:
                # Get file extension
                extension = file_path.suffix.lower() or "no_extension"
                
                # Create destination path based on type
                destination = self.base_path / "organized" / extension[1:] / file_path.name
                
                operation = FileOperation(
                    source=str(file_path),
                    destination=str(destination),
                    operation="move",
                    reason=f"File type: {extension}"
                )
                operations.append(operation)
                
            except Exception as e:
                logger.error(f"Error processing file {file_path}: {e}")
                continue
        
        return operations
    
    def _extract_category(self, analysis: str) -> str:
        """Extract category from analysis text"""
        # Simple keyword-based extraction
        analysis_lower = analysis.lower()
        
        categories = {
            "financial": ["financial", "budget", "invoice", "payment", "tax"],
            "reports": ["report", "analysis", "summary", "findings"],
            "contracts": ["contract", "agreement", "legal", "terms"],
            "correspondence": ["email", "letter", "memo", "correspondence"],
            "technical": ["technical", "specification", "documentation", "manual"],
            "presentations": ["presentation", "slides", "deck"],
        }
        
        for category, keywords in categories.items():
            if any(keyword in analysis_lower for keyword in keywords):
                return category
        
        return "general"
    
    def _get_destination_path(self, file_path: Path, category: str) -> Path:
        """Get destination path for a file based on category"""
        return self.base_path / "organized" / category / file_path.name
    
    def _execute_operations(self, operations: List[FileOperation]):
        """Execute file operations"""
        for operation in operations:
            try:
                source = Path(operation.source)
                destination = Path(operation.destination)
                
                # Create destination directory if it doesn't exist
                destination.parent.mkdir(parents=True, exist_ok=True)
                
                if operation.operation == "move":
                    shutil.move(str(source), str(destination))
                    logger.info(f"Moved {source} to {destination}")
                elif operation.operation == "copy":
                    shutil.copy2(str(source), str(destination))
                    logger.info(f"Copied {source} to {destination}")
                elif operation.operation == "delete":
                    source.unlink()
                    logger.info(f"Deleted {source}")
                
            except Exception as e:
                logger.error(f"Error executing operation {operation.operation} on {operation.source}: {e}")