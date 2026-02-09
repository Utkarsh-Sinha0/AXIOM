"""
AXIOM Urban V3.0 - OCR Service

Sprint 2 Task S2-T3: Extract text from PDFs and images using Tesseract OCR.
"""

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.core.logging import get_logger
from app.application.services.parsers.base import BaseParser, ParseResult

logger = get_logger(__name__)


@dataclass
class OCRResult:
    """Result of OCR extraction (internal)."""
    
    success: bool
    text: str
    pages_processed: int
    confidence: float
    errors: list[str]


class OCRService(BaseParser):
    """
    OCR service for extracting text from PDFs and images.
    
    Uses Tesseract OCR for text extraction. Falls back gracefully
    if Tesseract is not installed.
    """
    
    def __init__(self):
        self.tesseract_available = self._check_tesseract()
        self.supported_image_extensions = {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}
        self.supported_pdf_extensions = {".pdf"}
    
    async def parse_file(self, file_path: Path) -> ParseResult:
        """Parse file using OCR/Text Extraction."""
        result = self.extract_text(file_path)
        
        return ParseResult(
            success=result.success,
            data={"text": result.text},
            fields=[],
            metadata={
                "pages_processed": result.pages_processed,
                "confidence": result.confidence
            },
            errors=result.errors
        )

    async def parse_content(self, content: bytes, mime_type: str = "application/octet-stream") -> ParseResult:
        """
        Parse raw content. 
        
        Note: Tesseract works on files, so we need to save to a temp file first.
        """
        with tempfile.NamedTemporaryFile(suffix=self._get_suffix_from_mime(mime_type), delete=False) as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)
            
        try:
            return await self.parse_file(tmp_path)
        finally:
            try:
                tmp_path.unlink()
            except Exception:
                pass

    def _get_suffix_from_mime(self, mime_type: str) -> str:
        if "pdf" in mime_type:
            return ".pdf"
        if "png" in mime_type:
            return ".png"
        if "jpeg" in mime_type:
            return ".jpg"
        return ".bin"

    def _check_tesseract(self) -> bool:
        """Check if Tesseract OCR is available."""
        try:
            result = subprocess.run(
                ["tesseract", "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                logger.debug("Tesseract OCR available")
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
        
        logger.warning("Tesseract OCR not available - OCR functionality disabled")
        return False
    
    def extract_text(self, file_path: Path) -> OCRResult:
        """
        Extract text from a file using OCR.
        
        Args:
            file_path: Path to the image or PDF file
            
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
        
        if ext in self.supported_image_extensions:
            return self._extract_from_image(file_path)
        elif ext in self.supported_pdf_extensions:
            return self._extract_from_pdf(file_path)
        else:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[f"Unsupported file type: {ext}"],
            )
    
    def _extract_from_image(self, image_path: Path) -> OCRResult:
        """Extract text from a single image."""
        if not self.tesseract_available:
            return self._mock_ocr_result(image_path)
        
        try:
            # Run Tesseract
            result = subprocess.run(
                [
                    "tesseract",
                    str(image_path),
                    "stdout",
                    "-l", "eng",
                    "--psm", "3",  # Fully automatic page segmentation
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            
            if result.returncode == 0:
                text = result.stdout.strip()
                confidence = self._estimate_confidence(text)
                
                return OCRResult(
                    success=True,
                    text=text,
                    pages_processed=1,
                    confidence=confidence,
                    errors=[],
                )
            else:
                return OCRResult(
                    success=False,
                    text="",
                    pages_processed=0,
                    confidence=0.0,
                    errors=[f"Tesseract error: {result.stderr}"],
                )
                
        except subprocess.TimeoutExpired:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=["OCR timeout - image may be too large"],
            )
        except Exception as e:
            return OCRResult(
                success=False,
                text="",
                pages_processed=0,
                confidence=0.0,
                errors=[f"OCR error: {str(e)}"],
            )
    
    def _extract_from_pdf(self, pdf_path: Path) -> OCRResult:
        """Extract text from a PDF file."""
        # First try to extract embedded text using pdftotext or similar
        # If that fails or returns little text, fall back to OCR
        
        embedded_text = self._try_extract_embedded_text(pdf_path)
        
        if embedded_text and len(embedded_text.strip()) > 50:
            # PDF has embedded text
            return OCRResult(
                success=True,
                text=embedded_text,
                pages_processed=1,  # Estimate
                confidence=0.95,  # High confidence for embedded text
                errors=[],
            )
        
        # Fall back to OCR (requires pdf2image or similar)
        if not self.tesseract_available:
            return self._mock_ocr_result(pdf_path)
        
        # For now, return a message that full PDF OCR requires additional deps
        return OCRResult(
            success=False,
            text=embedded_text or "",
            pages_processed=0,
            confidence=0.0,
            errors=["PDF OCR requires pdf2image and poppler - install with: pip install pdf2image"],
        )
    
    def _try_extract_embedded_text(self, pdf_path: Path) -> Optional[str]:
        """Try to extract embedded text from PDF without OCR."""
        # Try PyPDF2 if available
        try:
            from PyPDF2 import PdfReader
            
            reader = PdfReader(str(pdf_path))
            text_parts = []
            
            for page in reader.pages[:20]:  # Limit to first 20 pages
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            
            return "\n".join(text_parts)
        except ImportError:
            pass # Try next method
        except Exception as e:
            logger.warning(f"Failed to extract PDF text with PyPDF2: {e}")
            
        try:
            # Try using pdftotext if available
            result = subprocess.run(
                ["pdftotext", "-layout", str(pdf_path), "-"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
        
        return None
    
    def _estimate_confidence(self, text: str) -> float:
        """Estimate OCR confidence based on text quality indicators."""
        if not text:
            return 0.0
        
        # Simple heuristics for confidence
        word_count = len(text.split())
        
        if word_count == 0:
            return 0.0
        
        # Count "garbage" characters
        garbage_chars = sum(1 for c in text if not c.isalnum() and c not in " \n.,;:-'\"()")
        garbage_ratio = garbage_chars / len(text)
        
        # High garbage ratio = low confidence
        if garbage_ratio > 0.3:
            return 0.3
        elif garbage_ratio > 0.15:
            return 0.5
        elif garbage_ratio > 0.05:
            return 0.7
        else:
            return 0.85
    
    def _mock_ocr_result(self, file_path: Path) -> OCRResult:
        """
        Return a mock result when Tesseract is not available.
        """
        return OCRResult(
            success=False,
            text="",
            pages_processed=0,
            confidence=0.0,
            errors=[
                "Tesseract OCR is not installed/configured.",
                "Please install Tesseract OCR or upload a PDF with embedded text."
            ],
        )
    
    @property
    def is_available(self) -> bool:
        """Check if OCR service is available."""
        return self.tesseract_available
