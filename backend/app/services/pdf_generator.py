"""Compatibility re-export for app.services.pdf_generator"""
from app.application.services.pdf_generator import PDFGenerator

# Check if PDFGenerationError exists in the module
try:
    from app.application.services.pdf_generator import PDFGenerationError
except ImportError:
    class PDFGenerationError(Exception):
        """PDF generation failed."""
        pass

__all__ = ["PDFGenerator", "PDFGenerationError"]
