"""
Tests for OCR Service

Sprint 2 Task S2-T3: Verify OCR functionality.
"""

import pytest
import tempfile
from pathlib import Path

from app.application.services.parsers.ocr_service import OCRService, OCRResult


class TestOCRServiceInit:
    """Tests for OCR service initialization."""

    def test_service_creation(self):
        """Should create OCR service."""
        service = OCRService()
        assert service is not None

    def test_supported_extensions(self):
        """Should have correct supported extensions."""
        service = OCRService()
        assert ".png" in service.supported_image_extensions
        assert ".jpg" in service.supported_image_extensions
        assert ".pdf" in service.supported_pdf_extensions


class TestOCRResult:
    """Tests for OCRResult dataclass."""

    def test_result_creation(self):
        """Test creating OCR result."""
        result = OCRResult(
            success=True,
            text="Sample extracted text",
            pages_processed=1,
            confidence=0.85,
            errors=[],
        )
        assert result.success
        assert result.text == "Sample extracted text"
        assert result.confidence == 0.85

    def test_failed_result(self):
        """Test creating failed result."""
        result = OCRResult(
            success=False,
            text="",
            pages_processed=0,
            confidence=0.0,
            errors=["File not found"],
        )
        assert not result.success
        assert len(result.errors) == 1


class TestFileExtraction:
    """Tests for file extraction."""

    def test_extract_nonexistent_file(self):
        """Should fail for non-existent file."""
        service = OCRService()
        result = service.extract_text(Path("/nonexistent/file.png"))
        
        assert not result.success
        assert "not found" in result.errors[0].lower()

    def test_extract_unsupported_type(self):
        """Should fail for unsupported file type."""
        service = OCRService()
        
        with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
            temp_path = Path(f.name)
        
        try:
            result = service.extract_text(temp_path)
            assert not result.success
            assert "Unsupported" in result.errors[0]
        finally:
            temp_path.unlink()


class TestConfidenceEstimation:
    """Tests for confidence estimation."""

    def test_empty_text_zero_confidence(self):
        """Empty text should have zero confidence."""
        service = OCRService()
        confidence = service._estimate_confidence("")
        assert confidence == 0.0

    def test_clean_text_high_confidence(self):
        """Clean text should have high confidence."""
        service = OCRService()
        text = "This is clean readable text from a traffic survey"
        confidence = service._estimate_confidence(text)
        assert confidence >= 0.7

    def test_garbage_text_low_confidence(self):
        """Garbage text should have low confidence."""
        service = OCRService()
        text = "@#$%^&*()!@#$%^&*@#$%"
        confidence = service._estimate_confidence(text)
        assert confidence <= 0.5


class TestIsAvailable:
    """Tests for availability check."""

    def test_is_available_property(self):
        """Should expose availability status."""
        service = OCRService()
        # This will be True or False depending on Tesseract installation
        assert isinstance(service.is_available, bool)

