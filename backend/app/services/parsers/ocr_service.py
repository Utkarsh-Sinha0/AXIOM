"""
AXIOM Urban V3.0 - OCR Service

Extracts text from images and PDFs using Tesseract OCR.
"""

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class OCRResult:
    """Result of OCR extraction."""
    success: bool
    text: str
    pages_processed: int
    confidence: float
    errors: list[str] = field(default_factory=list)
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class OCRService:
    """
    OCR service for extracting text from images and PDFs.
    
    Uses Tesseract OCR when available, falls back to placeholder extraction.
    """
    
    def __init__(self):
        """Initialize OCR service."""
        self._tesseract_available = self._check_tesseract()
        
        # Supported file extensions
        self.supported_image_extensions = {".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif"}
        self.supported_pdf_extensions = {".pdf"}
    
    def _check_tesseract(self) -> bool:
        """Check if Tesseract is available."""
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False
    
    @property
    def is_available(self) -> bool:
        """Check if OCR is available."""
        return self._tesseract_available
    
    def extract_text(self, file_path: Path) -> OCRResult:
        """
        Extract text from image or PDF file.
        
        Args:
            file_path: Path to file
            
        Returns:
            OCRResult with extracted text
        """
        if not file_path.exists():
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[f"File not found: {file_path}"],
            )
        
        ext = file_path.suffix.lower()
        
        # Check supported extensions
        if ext not in self.supported_image_extensions and ext not in self.supported_pdf_extensions:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[f"Unsupported file type: {ext}"],
            )
        
        try:
            if ext in self.supported_pdf_extensions:
                return self._extract_from_pdf(file_path)
            else:
                return self._extract_from_image(file_path)
        except Exception as e:
            logger.error(f"OCR extraction failed: {e}")
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[str(e)],
            )
    
    def _extract_from_image(self, file_path: Path) -> OCRResult:
        """Extract text from image file."""
        if not self._tesseract_available:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[
                    "Tesseract OCR is not installed. "
                    "Please install Tesseract or enter the data manually."
                ],
            )
        
        try:
            import pytesseract
            from PIL import Image
            
            image = Image.open(file_path)
            text = pytesseract.image_to_string(image)
            confidence = self._estimate_confidence(text)
            
            return OCRResult(
                success=True,
                text=text,
                pages_processed=1,
                confidence=confidence,
                errors=[],
            )
        except Exception as e:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[str(e)],
            )
    
    def _extract_from_pdf(self, file_path: Path) -> OCRResult:
        """Extract text from PDF file."""
        try:
            import fitz  # PyMuPDF
            
            doc = fitz.open(str(file_path))
            text_parts = []
            
            for page in doc:
                text_parts.append(page.get_text())
            
            doc.close()
            text = "\n".join(text_parts)
            confidence = self._estimate_confidence(text)
            
            return OCRResult(
                success=True,
                text=text,
                pages_processed=len(doc) if doc else 0,
                confidence=confidence,
                errors=[],
            )
        except ImportError:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[
                    "PyMuPDF is not installed. "
                    "Install with: pip install PyMuPDF  -- or enter the data manually."
                ],
            )
        except Exception as e:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[str(e)],
            )
    
    def _estimate_confidence(self, text: str) -> float:
        """
        Estimate confidence of extracted text.
        
        Args:
            text: Extracted text
            
        Returns:
            Confidence score between 0 and 1
        """
        if not text or len(text.strip()) == 0:
            return 0.0
        
        # Count alphanumeric vs special characters
        alnum_count = sum(1 for c in text if c.isalnum())
        special_count = sum(1 for c in text if not c.isalnum() and not c.isspace())
        total_chars = len(text.replace(" ", "").replace("\n", ""))
        
        if total_chars == 0:
            return 0.0
        
        # Higher ratio of alphanumeric = higher confidence
        alnum_ratio = alnum_count / total_chars
        
        # Check for readable words
        words = text.split()
        if len(words) == 0:
            return 0.0
        
        # Average word length (realistic range: 3-10)
        avg_word_len = sum(len(w) for w in words) / len(words)
        word_score = 1.0 if 3 <= avg_word_len <= 10 else 0.5
        
        # Combine scores
        confidence = (alnum_ratio * 0.6 + word_score * 0.4)
        
        return min(max(confidence, 0.0), 1.0)
