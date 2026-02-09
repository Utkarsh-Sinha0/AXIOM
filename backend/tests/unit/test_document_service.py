"""
Unit Tests for Document Service
"""

from io import BytesIO
from pathlib import Path
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.application.services.document_service import DocumentService
from app.application.services.parsers.base import ParseResult
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel
from app.infrastructure.database.models.documents import Document


class DummyUpload:
    """Lightweight UploadFile stand-in."""

    def __init__(self, filename: str, content_type: str, content: bytes) -> None:
        self.filename = filename
        self.content_type = content_type
        self.file = BytesIO(content)
        self.size = len(content)


class TestDocumentService:
    """Test DocumentService behavior."""

    @pytest.fixture
    def mock_session(self):
        session = AsyncMock()
        session.add = MagicMock()
        session.commit = AsyncMock()
        session.refresh = AsyncMock()
        session.delete = AsyncMock()
        session.get = AsyncMock()
        session.execute = AsyncMock()
        return session

    @pytest.fixture
    def document_service(self, mock_session):
        service = DocumentService(mock_session)
        storage = MagicMock()
        storage.save_file = AsyncMock(return_value="uploads/test.zip")
        storage.get_file_path = MagicMock(return_value=Path("uploads/test.zip"))
        storage.delete_file = MagicMock()
        storage.base_path = Path("uploads")
        service.storage = storage
        service._extract_zip_payload = AsyncMock(
            return_value=ParseResult(
                success=True,
                data={"traffic_data": [{"latitude": 12.9, "longitude": 77.6, "peak_hour_volume": 3200}]},
                fields=[],
            )
        )
        return service

    def test_determine_source_type_by_content_type(self, document_service):
        assert document_service._determine_source_type("text/csv", "file.csv") == DataSource.CSV_UPLOAD
        assert document_service._determine_source_type("application/pdf", "file.pdf") == DataSource.PDF_SCAN
        assert document_service._determine_source_type("image/png", "file.png") == DataSource.IMAGE_OCR

    def test_determine_source_type_by_extension(self, document_service):
        assert document_service._determine_source_type("application/octet-stream", "file.csv") == DataSource.CSV_UPLOAD
        assert document_service._determine_source_type("application/octet-stream", "file.pdf") == DataSource.PDF_SCAN
        assert document_service._determine_source_type("application/octet-stream", "file.jpg") == DataSource.IMAGE_OCR
        assert document_service._determine_source_type("application/octet-stream", "file.zip") == DataSource.MANUAL_ENTRY
        assert document_service._determine_source_type("application/octet-stream", "file.unknown") == DataSource.MANUAL_ENTRY

    @pytest.mark.asyncio
    async def test_upload_document_success(self, document_service, mock_session):
        upload = DummyUpload("test.zip", "application/zip", b"PK\x03\x04dummy")

        doc = await document_service.upload_document(upload, trust_level=TrustLevel.MEDIUM)

        assert isinstance(doc, Document)
        assert doc.filename == "test.zip"
        assert doc.content_type == "application/zip"
        assert doc.file_size_bytes == upload.size
        assert doc.status == "completed"
        assert doc.trust_level == TrustLevel.MEDIUM
        assert doc.source_type == DataSource.MANUAL_ENTRY
        assert mock_session.add.call_count >= 1
        assert mock_session.commit.await_count >= 1

    @pytest.mark.asyncio
    async def test_upload_document_extraction_error(self, document_service):
        document_service._extract_zip_payload = AsyncMock(
            return_value=ParseResult(success=False, data=None, fields=[], errors=["AI failed"])
        )
        upload = DummyUpload("test.zip", "application/zip", b"PK\x03\x04dummy")

        doc = await document_service.upload_document(upload, trust_level=TrustLevel.LOW)

        assert doc.status == "failed"
        assert "AI failed" in (doc.error_message or "")

    @pytest.mark.asyncio
    async def test_upload_document_rejects_non_zip(self, document_service):
        upload = DummyUpload("test.csv", "text/csv", b"road_name,traffic_count\nMG Road,2500")

        with pytest.raises(ValueError):
            await document_service.upload_document(upload, trust_level=TrustLevel.LOW)

    @pytest.mark.asyncio
    async def test_get_document(self, document_service, mock_session):
        doc_id = uuid4()
        mock_doc = Document(
            id=doc_id,
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=100,
            storage_path="uploads/test.csv",
            trust_level=TrustLevel.MEDIUM,
            source_type=DataSource.CSV_UPLOAD,
            status="completed",
        )
        mock_session.get.return_value = mock_doc

        result = await document_service.get_document(doc_id)
        assert result.id == doc_id

    @pytest.mark.asyncio
    async def test_list_documents(self, document_service, mock_session):
        doc1 = Document(
            id=uuid4(),
            filename="a.csv",
            content_type="text/csv",
            file_size_bytes=100,
            storage_path="uploads/a.csv",
            trust_level=TrustLevel.MEDIUM,
            source_type=DataSource.CSV_UPLOAD,
            status="completed",
        )
        doc2 = Document(
            id=uuid4(),
            filename="b.pdf",
            content_type="application/pdf",
            file_size_bytes=200,
            storage_path="uploads/b.pdf",
            trust_level=TrustLevel.HIGH,
            source_type=DataSource.PDF_SCAN,
            status="completed",
        )
        result = MagicMock()
        result.scalars.return_value.all.return_value = [doc1, doc2]
        mock_session.execute.return_value = result

        docs = await document_service.list_documents(limit=10, offset=0)
        assert len(docs) == 2
        assert docs[0].filename == "a.csv"

    @pytest.mark.asyncio
    async def test_delete_document(self, document_service, mock_session):
        doc_id = uuid4()
        mock_doc = Document(
            id=doc_id,
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=100,
            storage_path="uploads/test.csv",
            trust_level=TrustLevel.MEDIUM,
            source_type=DataSource.CSV_UPLOAD,
            status="completed",
        )
        mock_session.get.return_value = mock_doc

        result = await document_service.delete_document(doc_id)
        assert result is True
        document_service.storage.delete_file.assert_called_once_with("uploads/test.csv")
