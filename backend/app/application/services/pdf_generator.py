"""
AXIOM Urban V2.0 - PDF Generator Service

Generates PDF reports from HTML templates using WeasyPrint.
"""

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional
from uuid import UUID

from jinja2 import Environment, FileSystemLoader, TemplateError

logger = logging.getLogger(__name__)


class PDFGenerationError(Exception):
    """Exception raised when PDF generation fails."""
    
    def __init__(self, message: str, template_name: Optional[str] = None):
        self.template_name = template_name
        super().__init__(f"PDF generation failed: {message}")


class PDFGenerator:
    """
    PDF Generator Service.
    
    Uses Jinja2 for templating and WeasyPrint for HTML-to-PDF conversion.
    
    Usage:
        generator = PDFGenerator(template_dir="app/templates")
        pdf_bytes = await generator.generate(
            template="report.html",
            context={"job_id": "xxx", "summary": "..."}
        )
    """
    
    def __init__(self, template_dir: str | Path | None = None):
        """
        Initialize PDF generator.
        
        Args:
            template_dir: Path to templates directory
        """
        if template_dir is None:
            # Default to app/templates relative to this file
            template_dir = Path(__file__).resolve().parents[2] / "templates"
        
        self.template_dir = Path(template_dir)
        
        # Initialize Jinja2 environment
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        
        # Add custom filters
        self.jinja_env.filters["round"] = lambda x, n=0: round(x, n) if x is not None else 0
        
        logger.info(f"PDFGenerator initialized with templates from {self.template_dir}")
    
    async def generate(
        self,
        template: str,
        context: dict[str, Any],
    ) -> bytes:
        """
        Generate PDF from template and context.
        
        Args:
            template: Template filename (e.g., "report.html")
            context: Template context variables
        
        Returns:
            PDF file as bytes
        
        Raises:
            PDFGenerationError: If generation fails
        """
        try:
            # Render HTML
            html_content = await self._render_template(template, context)
            
            # Convert to PDF
            pdf_bytes = await self._html_to_pdf(html_content)
            
            logger.info(
                f"Generated PDF: {len(pdf_bytes)} bytes",
                extra={"template": template, "job_id": context.get("job_id")},
            )
            
            return pdf_bytes
        
        except TemplateError as e:
            error_msg = f"Template rendering error: {e}"
            logger.error(error_msg, extra={"template": template})
            raise PDFGenerationError(error_msg) from e
        
        except Exception as e:
            error_msg = f"PDF generation failed: {e}"
            logger.exception(error_msg, extra={"template": template})
            raise PDFGenerationError(error_msg) from e
    
    async def _render_template(
        self,
        template_name: str,
        context: dict[str, Any],
    ) -> str:
        """
        Render Jinja2 template with context.
        
        Args:
            template_name: Template filename
            context: Template context
        
        Returns:
            Rendered HTML string
        """
        # Add default context values
        default_context = {
            "current_year": datetime.utcnow().year,
            "generated_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "compliance_score": 0,
            "critical_link_count": 0,
            "total_links": 0,
            "junction_count": 0,
            "center_lat": 0.0,
            "center_lon": 0.0,
            "radius_m": 2500,
            "duration_sec": 0,
            "summary": "Analysis summary not available.",
            "critical_links": [],
            "braess_analysis": None,
            "recommendations": [],
            "compliance_details": [],
            "geometry_svgs": {},
        }
        
        # Merge with provided context
        full_context = {**default_context, **context}
        
        template = self.jinja_env.get_template(template_name)
        return template.render(**full_context)
    
    async def _html_to_pdf(self, html_content: str) -> bytes:
        """
        Convert HTML to PDF using WeasyPrint.
        
        Args:
            html_content: Rendered HTML string
        
        Returns:
            PDF as bytes
        """
        try:
            from weasyprint import HTML
            from weasyprint.text.fonts import FontConfiguration
            
            font_config = FontConfiguration()
            
            # Create HTML document from string
            html_doc = HTML(string=html_content, base_url=str(self.template_dir))
            
            # Generate PDF
            pdf_bytes = html_doc.write_pdf(font_config=font_config)
            
            if not pdf_bytes:
                raise PDFGenerationError("WeasyPrint returned empty PDF")
            
            return pdf_bytes
        
        except ImportError as e:
            logger.error("WeasyPrint not installed. Install with: pip install weasyprint")
            raise PDFGenerationError(f"WeasyPrint not available: {e}") from e
        
        except OSError as e:
            # Font or system library errors
            logger.error(f"System error during PDF generation: {e}")
            raise PDFGenerationError(f"PDF generation system error: {e}") from e
        
        except MemoryError as e:
            logger.error("Memory error during PDF generation - report may be too large")
            raise PDFGenerationError("PDF generation ran out of memory") from e
        
        except Exception as e:
            logger.exception(f"WeasyPrint conversion failed: {e}")
            raise PDFGenerationError(f"PDF conversion failed: {e}") from e
    
    async def generate_html(
        self,
        template: str,
        context: dict[str, Any],
    ) -> str:
        """
        Generate HTML only (for debugging or HTML export).
        
        Args:
            template: Template filename
            context: Template context
        
        Returns:
            Rendered HTML string
        """
        return await self._render_template(template, context)
    
    def validate_template(self, template: str) -> bool:
        """
        Check if template exists and is valid.
        
        Args:
            template: Template filename
        
        Returns:
            True if template is valid
        """
        try:
            self.jinja_env.get_template(template)
            return True
        except TemplateError:
            return False


def get_pdf_generator() -> PDFGenerator:
    """Get PDF generator instance."""
    return PDFGenerator()
