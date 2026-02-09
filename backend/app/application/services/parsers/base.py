"""
AXIOM Urban V3.0 - Base Parser Interface

Sprint 2: Abstract base class for all document parsers.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional

from app.infrastructure.database.models.data_trust import ExtractedField


class ParseResult:
    """Generic result container for any parser."""
    
    def __init__(
        self,
        success: bool,
        data: Any,  # The structured data (JSON-compatible)
        fields: list[ExtractedField],  # Summary fields with confidence
        errors: list[str] = None,
        warnings: list[str] = None,
        metadata: dict[str, Any] = None,
    ):
        self.success = success
        self.data = data
        self.fields = fields or []
        self.errors = errors or []
        self.warnings = warnings or []
        self.metadata = metadata or {}


class BaseParser(ABC):
    """
    Abstract base class for document parsers.
    
    All parsers must implement the parse_file method.
    """
    
    @abstractmethod
    async def parse_file(self, file_path: Path) -> ParseResult:
        """
        Parse a file and return structured data.
        
        Args:
            file_path: Path to the file on disk
            
        Returns:
            ParseResult containing extracted data and metrics
        """
        pass

    @abstractmethod
    async def parse_content(self, content: bytes, mime_type: str) -> ParseResult:
        """
        Parse raw content bytes.
        
        Args:
            content: File content bytes
            mime_type: File MIME type
            
        Returns:
            ParseResult
        """
        pass
