"""
AXIOM Urban V2.0 - Report Storage Tests

Tests for the report storage service.
"""

import os
import uuid
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock, MagicMock

from app.application.services.report_storage import ReportStorage, ReportStorageError


class TestReportStorage:
    """Tests for ReportStorage class."""
    
    @pytest.fixture
    def temp_reports_dir(self, tmp_path):
        """Create temporary reports directory."""
        reports_dir = tmp_path / "reports"
        reports_dir.mkdir()
        return reports_dir
    
    @pytest.fixture
    def storage(self, temp_reports_dir):
        """Create storage instance with temp directory."""
        return ReportStorage(session=None, base_dir=temp_reports_dir)
    
    @pytest.fixture
    def sample_pdf(self):
        """Create sample PDF bytes."""
        return b"%PDF-1.4\n1 0 obj\n<<\n/Type /Catalog\n>>\nendobj\ntrailer\n<<\n/Root 1 0 R\n>>\n%%EOF"
    
    @pytest.fixture
    def sample_html(self):
        """Create sample HTML."""
        return "<html><body>Test Report</body></html>"
    
    @pytest.mark.asyncio
    async def test_save_pdf_success(self, storage, sample_pdf, temp_reports_dir):
        """Test successful PDF save."""
        job_id = uuid.uuid4()
        
        result = await storage.save(job_id, sample_pdf)
        
        assert result["success"] is True
        assert result["pdf_path"] is not None
        assert result["file_size_kb"] >= 0
        
        # Verify file exists
        pdf_path = Path(result["pdf_path"])
        assert pdf_path.exists()
        assert pdf_path.read_bytes() == sample_pdf
    
    @pytest.mark.asyncio
    async def test_save_pdf_with_html(self, storage, sample_pdf, sample_html, temp_reports_dir):
        """Test saving both PDF and HTML."""
        job_id = uuid.uuid4()
        
        result = await storage.save(job_id, sample_pdf, sample_html)
        
        assert result["success"] is True
        assert result["html_path"] is not None
        
        # Verify HTML file exists
        html_path = Path(result["html_path"])
        assert html_path.exists()
        assert sample_html in html_path.read_text()
    
    @pytest.mark.asyncio
    async def test_save_with_string_job_id(self, storage, sample_pdf):
        """Test save with string job ID."""
        job_id = str(uuid.uuid4())
        
        result = await storage.save(job_id, sample_pdf)
        
        assert result["success"] is True
    
    @pytest.mark.asyncio
    async def test_save_permission_error(self, temp_reports_dir, sample_pdf):
        """Test handling of permission errors."""
        storage = ReportStorage(session=None, base_dir=temp_reports_dir)
        
        with patch.object(storage, '_write_file', side_effect=PermissionError("Access denied")):
            result = await storage.save(uuid.uuid4(), sample_pdf)
        
        assert result["success"] is False
        assert "permission" in result["error"].lower()
    
    @pytest.mark.asyncio
    async def test_save_os_error(self, temp_reports_dir, sample_pdf):
        """Test handling of OS errors (e.g., disk full)."""
        storage = ReportStorage(session=None, base_dir=temp_reports_dir)
        
        with patch.object(storage, '_write_file', side_effect=OSError("Disk full")):
            result = await storage.save(uuid.uuid4(), sample_pdf)
        
        assert result["success"] is False
        assert "error" in result
    
    def test_get_public_url(self, storage):
        """Test public URL generation."""
        job_id = uuid.uuid4()
        
        url = storage.get_public_url(job_id)
        
        assert url.startswith("/static/reports/")
        assert str(job_id) in url
        assert url.endswith(".pdf")
    
    def test_get_public_url_with_string_id(self, storage):
        """Test public URL with string job ID."""
        job_id = "test-job-123"
        
        url = storage.get_public_url(job_id)
        
        assert job_id in url
    
    @pytest.mark.asyncio
    async def test_get_report_path_exists(self, storage, sample_pdf, temp_reports_dir):
        """Test getting path for existing report."""
        job_id = uuid.uuid4()
        
        # Save first
        await storage.save(job_id, sample_pdf)
        
        # Get path
        path = await storage.get_report_path(job_id)
        
        assert path is not None
        assert str(job_id) in path
    
    @pytest.mark.asyncio
    async def test_get_report_path_not_exists(self, storage):
        """Test getting path for non-existent report."""
        job_id = uuid.uuid4()
        
        path = await storage.get_report_path(job_id)
        
        assert path is None
    
    @pytest.mark.asyncio
    async def test_delete_report(self, storage, sample_pdf, sample_html, temp_reports_dir):
        """Test report deletion."""
        job_id = uuid.uuid4()
        
        # Save first
        result = await storage.save(job_id, sample_pdf, sample_html)
        pdf_path = Path(result["pdf_path"])
        html_path = Path(result["html_path"])
        
        assert pdf_path.exists()
        assert html_path.exists()
        
        # Delete
        deleted = await storage.delete_report(job_id)
        
        assert deleted is True
        assert not pdf_path.exists()
        assert not html_path.exists()
    
    def test_get_disk_usage(self, storage, temp_reports_dir):
        """Test disk usage statistics."""
        # Create some test files
        (temp_reports_dir / "test1.pdf").write_bytes(b"test" * 100)
        (temp_reports_dir / "test2.pdf").write_bytes(b"test" * 200)
        
        usage = storage.get_disk_usage()
        
        assert usage["total_files"] == 2
        assert usage["total_size_mb"] > 0
        assert usage["directory"] == str(temp_reports_dir)


class TestReportStorageWithDatabase:
    """Tests for ReportStorage with database integration."""
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session."""
        session = AsyncMock()
        session.commit = AsyncMock()
        session.add = Mock()
        return session
    
    @pytest.mark.asyncio
    async def test_save_updates_database(self, tmp_path, mock_session):
        """Test that save updates the database."""
        storage = ReportStorage(session=mock_session, base_dir=tmp_path)
        
        job_id = uuid.uuid4()
        pdf_bytes = b"%PDF-test"
        
        # Mock database response (no existing report) - use awaitable result
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = None
        mock_session.execute = AsyncMock(return_value=mock_result)
        
        result = await storage.save(job_id, pdf_bytes)
        
        assert result["success"] is True
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_save_updates_existing_report(self, tmp_path, mock_session):
        """Test that save updates existing report record."""
        storage = ReportStorage(session=mock_session, base_dir=tmp_path)
        
        job_id = uuid.uuid4()
        pdf_bytes = b"%PDF-test"
        
        # Mock existing report with proper attributes
        existing_report = Mock()
        existing_report.pdf_path = None
        existing_report.html_path = None
        existing_report.file_size_kb = None
        
        mock_result = Mock()
        mock_result.scalar_one_or_none.return_value = existing_report
        mock_session.execute = AsyncMock(return_value=mock_result)
        
        result = await storage.save(job_id, pdf_bytes)
        
        assert result["success"] is True
        # Should update existing, not add new
        mock_session.add.assert_not_called()
        mock_session.commit.assert_called_once()
        # Verify path was updated
        assert existing_report.pdf_path is not None

