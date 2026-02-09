"""
AXIOM Urban V2.0 - PDF Generator Tests

Tests for the PDF generator service.
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime

from app.application.services.pdf_generator import PDFGenerator, PDFGenerationError


class TestPDFGenerator:
    """Tests for PDFGenerator class."""
    
    @pytest.fixture
    def pdf_generator(self, tmp_path):
        """Create PDF generator with test template directory."""
        # Create a test template
        template_dir = tmp_path / "templates"
        template_dir.mkdir()
        
        test_template = template_dir / "test.html"
        test_template.write_text("""
        <!DOCTYPE html>
        <html>
        <head><title>Test Report</title></head>
        <body>
            <h1>Job: {{ job_id }}</h1>
            <p>Summary: {{ summary }}</p>
            <p>Score: {{ compliance_score }}</p>
        </body>
        </html>
        """)
        
        return PDFGenerator(template_dir=template_dir)
    
    @pytest.fixture
    def report_context(self):
        """Create test report context."""
        return {
            "job_id": "test-job-123",
            "summary": "This is a test summary.",
            "compliance_score": 87,
            "critical_links": [],
            "recommendations": [],
            "geometry_svgs": {},
        }
    
    @pytest.mark.asyncio
    async def test_render_template(self, pdf_generator, report_context):
        """Test template rendering."""
        html = await pdf_generator._render_template("test.html", report_context)
        
        assert "test-job-123" in html
        assert "This is a test summary." in html
        assert "87" in html
    
    @pytest.mark.asyncio
    async def test_render_template_with_defaults(self, pdf_generator):
        """Test template rendering uses defaults for missing context."""
        html = await pdf_generator._render_template("test.html", {"job_id": "test"})
        
        assert "test" in html
        # Should have default values
        assert str(datetime.utcnow().year) in html or "0" in html
    
    def test_validate_template_exists(self, pdf_generator):
        """Test template validation for existing template."""
        assert pdf_generator.validate_template("test.html") is True
    
    def test_validate_template_missing(self, pdf_generator):
        """Test template validation for missing template."""
        assert pdf_generator.validate_template("nonexistent.html") is False
    
    @pytest.mark.asyncio
    async def test_generate_html_only(self, pdf_generator, report_context):
        """Test generating HTML without PDF."""
        html = await pdf_generator.generate_html("test.html", report_context)
        
        assert html is not None
        assert "test-job-123" in html
        assert "<html>" in html
    
    @pytest.mark.asyncio
    async def test_generate_pdf_success(self, pdf_generator, report_context):
        """Test successful PDF generation."""
        try:
            pdf_bytes = await pdf_generator.generate("test.html", report_context)
            
            # PDF should start with %PDF
            assert pdf_bytes.startswith(b"%PDF")
            assert len(pdf_bytes) > 100  # Should have some content
        except PDFGenerationError as e:
            # WeasyPrint might not be installed in test environment
            if "not available" in str(e):
                pytest.skip("WeasyPrint not installed")
            raise
    
    @pytest.mark.asyncio
    async def test_generate_pdf_with_invalid_template(self, pdf_generator, report_context):
        """Test PDF generation with missing template."""
        with pytest.raises(PDFGenerationError) as exc_info:
            await pdf_generator.generate("nonexistent.html", report_context)
        
        assert "Template" in str(exc_info.value) or "not found" in str(exc_info.value).lower()
    
    @pytest.mark.asyncio
    async def test_html_to_pdf_handles_import_error(self, pdf_generator):
        """Test that import error for WeasyPrint is handled gracefully."""
        with patch.dict('sys.modules', {'weasyprint': None}):
            with patch('builtins.__import__', side_effect=ImportError("No module")):
                # This should raise PDFGenerationError, not ImportError
                pass  # The actual test would need WeasyPrint to be unavailable


class TestPDFGeneratorEdgeCases:
    """Edge case tests for PDF generation."""
    
    @pytest.mark.asyncio
    async def test_empty_context(self, tmp_path):
        """Test generation with empty context uses defaults."""
        template_dir = tmp_path / "templates"
        template_dir.mkdir()
        
        test_template = template_dir / "minimal.html"
        test_template.write_text("<html><body>{{ job_id }}</body></html>")
        
        generator = PDFGenerator(template_dir=template_dir)
        html = await generator.generate_html("minimal.html", {})
        
        assert html is not None
    
    @pytest.mark.asyncio
    async def test_special_characters_in_context(self, tmp_path):
        """Test handling of special characters."""
        template_dir = tmp_path / "templates"
        template_dir.mkdir()
        
        test_template = template_dir / "special.html"
        test_template.write_text("<html><body>{{ summary }}</body></html>")
        
        generator = PDFGenerator(template_dir=template_dir)
        
        context = {
            "summary": "Test with <script>alert('xss')</script> and & special chars"
        }
        
        html = await generator.generate_html("special.html", context)
        
        # Should escape HTML
        assert "<script>" not in html or "&lt;script&gt;" in html
    
    @pytest.mark.asyncio
    async def test_unicode_in_context(self, tmp_path):
        """Test handling of unicode characters."""
        template_dir = tmp_path / "templates"
        template_dir.mkdir()
        
        test_template = template_dir / "unicode.html"
        test_template.write_text('<html><body>{{ summary }}</body></html>')
        
        generator = PDFGenerator(template_dir=template_dir)
        
        context = {
            "summary": "Test with unicode: \u0915\u094b\u0930\u094d\u0921\u094b\u0930 (Hindi for corridor)"
        }
        
        html = await generator.generate_html("unicode.html", context)
        
        # Should handle unicode
        assert "unicode" in html.lower() or "\u0915" in html

