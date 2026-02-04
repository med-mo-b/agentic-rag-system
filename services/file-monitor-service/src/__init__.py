"""
File Monitor Service Package
"""
from .config import settings
from .schemas import FileDetectedEvent

__all__ = ["settings", "FileDetectedEvent"]