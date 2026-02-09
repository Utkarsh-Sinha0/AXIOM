"""
AXIOM Urban V3.0 - PDF Parser

Extracts text from PDF files for downstream parsing.
"""

import io
import logging

logger = logging.getLogger(__name__)


class PDFParser:
    """Extract text from PDF files."""

    def extract_text(self, file_content: bytes) -> str:
        """Extract raw text from a PDF file."""
        try:
            import pypdf

            reader = pypdf.PdfReader(io.BytesIO(file_content))
            text = ""
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
            return text
        except ImportError:
            logger.error("pypdf not installed. Please install it: pip install pypdf")
            return "Error: pypdf library not found. Cannot extract text."
        except Exception as exc:
            logger.error(f"Failed to parse PDF: {exc}")
            return f"Error parsing PDF: {exc}"


pdf_parser = PDFParser()

