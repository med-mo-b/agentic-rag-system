"""
File Monitor Service - Watches NAS directories and publishes file events to NATS
"""
import asyncio
import hashlib
import logging
import os
from pathlib import Path
from typing import Dict, Set
from datetime import datetime

from faststream.nats import NatsBroker
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent

from .config import settings
from .schemas import FileDetectedEvent

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize NATS broker
broker = NatsBroker(settings.NATS_URL)


class FileEventHandler(FileSystemEventHandler):
    """Handles file system events and publishes them to NATS"""
    
    def __init__(self, broker: NatsBroker, watch_path: str):
        self.broker = broker
        self.watch_path = Path(watch_path)
        self.processed_files: Set[str] = set()
        self.file_hashes: Dict[str, str] = {}
        
    def _get_file_hash(self, file_path: str) -> str:
        """Calculate SHA256 hash of a file"""
        sha256_hash = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(4096), b""):
                    sha256_hash.update(byte_block)
            return sha256_hash.hexdigest()
        except Exception as e:
            logger.error(f"Error hashing file {file_path}: {e}")
            return ""
    
    def _should_process_file(self, file_path: str) -> bool:
        """Check if file should be processed"""
        path = Path(file_path)
        
        # Skip hidden files and directories
        if any(part.startswith('.') for part in path.parts):
            return False
        
        # Skip temporary files
        if path.name.startswith('~') or path.name.endswith('.tmp'):
            return False
        
        # Only process supported file types
        supported_extensions = {
            '.txt', '.pdf', '.docx', '.doc', '.md', '.rst',
            '.html', '.htm', '.xml', '.json', '.csv', '.xlsx', '.xls'
        }
        if path.suffix.lower() not in supported_extensions:
            return False
        
        # Check if file was already processed
        file_hash = self._get_file_hash(file_path)
        if file_hash and file_hash in self.file_hashes.values():
            logger.debug(f"File {file_path} already processed (duplicate)")
            return False
        
        if file_hash:
            self.file_hashes[file_path] = file_hash
        
        return True
    
    async def _publish_file_event(self, file_path: str, event_type: str):
        """Publish file event to NATS"""
        if not self._should_process_file(file_path):
            return
        
        try:
            path = Path(file_path)
            relative_path = path.relative_to(self.watch_path)
            
            event = FileDetectedEvent(
                file_path=str(relative_path),
                absolute_path=file_path,
                file_name=path.name,
                file_size=path.stat().st_size,
                file_extension=path.suffix,
                event_type=event_type,
                timestamp=datetime.utcnow()
            )
            
            await broker.publish(
                event.model_dump_json(),
                subject="file.detected"
            )
            
            logger.info(f"Published {event_type} event for file: {file_path}")
            self.processed_files.add(file_path)
            
        except Exception as e:
            logger.error(f"Error publishing file event for {file_path}: {e}")
    
    def on_created(self, event: FileSystemEvent):
        """Handle file creation events"""
        if not event.is_directory:
            asyncio.create_task(
                self._publish_file_event(event.src_path, "created")
            )
    
    def on_modified(self, event: FileSystemEvent):
        """Handle file modification events"""
        if not event.is_directory and event.src_path not in self.processed_files:
            asyncio.create_task(
                self._publish_file_event(event.src_path, "modified")
            )


async def scan_existing_files(handler: FileEventHandler, watch_path: Path):
    """Scan and publish existing files on startup"""
    logger.info(f"Scanning existing files in {watch_path}")
    
    for root, dirs, files in os.walk(watch_path):
        # Skip hidden directories
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for file in files:
            file_path = os.path.join(root, file)
            await handler._publish_file_event(file_path, "existing")
    
    logger.info("Finished scanning existing files")


async def main():
    """Main entry point for the file monitor service"""
    logger.info("Starting File Monitor Service")
    logger.info(f"Watching path: {settings.WATCH_PATH}")
    logger.info(f"NATS URL: {settings.NATS_URL}")
    
    # Start NATS broker
    await broker.start()
    logger.info("Connected to NATS")
    
    # Create event handler
    event_handler = FileEventHandler(broker, settings.WATCH_PATH)
    
    # Scan existing files
    await scan_existing_files(event_handler, Path(settings.WATCH_PATH))
    
    # Start file system observer
    observer = Observer()
    observer.schedule(event_handler, settings.WATCH_PATH, recursive=True)
    observer.start()
    logger.info("File system observer started")
    
    try:
        # Keep the service running
        while True:
            await asyncio.sleep(settings.POLL_INTERVAL)
            logger.debug(f"Monitoring... Processed files: {len(event_handler.processed_files)}")
    except KeyboardInterrupt:
        observer.stop()
        logger.info("Stopping File Monitor Service")
    finally:
        observer.join()
        await broker.close()


if __name__ == "__main__":
    asyncio.run(main())