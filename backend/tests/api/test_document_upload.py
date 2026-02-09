"""
Tests for Document Upload API

Sprint 2 Task S2-T1: Verify document upload, retrieval, listing, and deletion.
"""

from datetime import datetime, timezone
from uuid import uuid4
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.infrastructure.database.models.documents import Document
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel
from app.infrastructure.database.session import get_db


class TestDocumentEndpoints:
    """Tests for document endpoints with mocked service layer."""

    @pytest.fixture
    def client(self):
        """Create test client with DB override."""
        async def get_db_override():
            yield AsyncMock()

        app.dependency_overrides[get_db] = get_db_override
        with TestClient(app) as test_client:
            yield test_client
        app.dependency_overrides.clear()

    def _build_document(self) -> Document:
        return Document(
            id=uuid4(),
            filename="test.zip",
            content_type="application/zip",
            file_size_bytes=1024,
            storage_path="uploads/test.zip",
            trust_level=TrustLevel.HIGH,
            source_type=DataSource.MANUAL_ENTRY,
            status="completed",
            created_at=datetime.now(timezone.utc),
        )

    def test_upload_document_returns_metadata(self, client):
        """Upload returns DocumentMetadata payload."""
        mock_doc = self._build_document()
        with patch(
            "app.application.services.document_service.DocumentService.upload_document",
            new=AsyncMock(return_value=mock_doc),
        ):
            response = client.post(
                "/api/v1/documents/upload",
                files={"file": ("test.zip", b"PK\x03\x04dummy", "application/zip")},
            )

        assert response.status_code == 201
        data = response.json()
        assert data["id"] == str(mock_doc.id)
        assert data["filename"] == "test.zip"
        assert data["content_type"] == "application/zip"
        assert data["file_size_bytes"] == 1024
        assert data["trust_level"] == TrustLevel.HIGH.value
        assert data["source_type"] == DataSource.MANUAL_ENTRY.value

    def test_get_document_not_found(self, client):
        """Unknown document returns 404."""
        with patch(
            "app.application.services.document_service.DocumentService.get_document",
            new=AsyncMock(return_value=None),
        ):
            response = client.get(f"/api/v1/documents/{uuid4()}")

        assert response.status_code == 404

    def test_list_documents_returns_list(self, client):
        """List documents returns array."""
        mock_docs = [self._build_document(), self._build_document()]
        with patch(
            "app.application.services.document_service.DocumentService.list_documents",
            new=AsyncMock(return_value=mock_docs),
        ):
            response = client.get("/api/v1/documents")

        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 2
        assert data[0]["filename"] == "test.zip"

    def test_delete_document_success(self, client):
        """Delete returns 204 when successful."""
        with patch(
            "app.application.services.document_service.DocumentService.delete_document",
            new=AsyncMock(return_value=True),
        ):
            response = client.delete(f"/api/v1/documents/{uuid4()}")

        assert response.status_code == 204

    def test_delete_document_not_found(self, client):
        """Delete returns 404 when document missing."""
        with patch(
            "app.application.services.document_service.DocumentService.delete_document",
            new=AsyncMock(return_value=False),
        ):
            response = client.delete(f"/api/v1/documents/{uuid4()}")

        assert response.status_code == 404
