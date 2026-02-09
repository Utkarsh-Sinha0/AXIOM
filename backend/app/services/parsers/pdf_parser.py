import logging
import io

logger = logging.getLogger(__name__)

class PDFParser:
    """
    Service to extract text and images from PDF files.
    """
    
    def extract_text(self, file_content: bytes) -> str:
        """
        Extracts raw text from a PDF file.
        """
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(file_content))
            text = ""
            for page in reader.pages:
                text += page.extract_text() + "\n"
            return text
        except ImportError:
            logger.error("pypdf not installed. Please install it: pip install pypdf")
            return "Error: pypdf library not found. Cannot extract text."
        except Exception as e:
            logger.error(f"Failed to parse PDF: {e}")
            return f"Error parsing PDF: {e}"

pdf_parser = PDFParser()
