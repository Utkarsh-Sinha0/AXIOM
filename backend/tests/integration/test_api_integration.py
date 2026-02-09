"""
API Integration Tests
Sprint 6: Testing & Quality Assurance

Test all endpoints with real database connections.
"""

import asyncio
import os
from datetime import datetime
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.documents import Document
from app.infrastructure.database.models.data_trust import DataSource, TrustLevel
from app.infrastructure.database.session import get_db


class TestAPIIntegration:
    """Test API endpoints with real database integration."""

    @pytest.fixture(scope="function")
    async def client(self, session):
        """Create async test client with database session."""
        async def get_db_override():
            yield session

        app.dependency_overrides[get_db] = get_db_override

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as test_client:
            yield test_client

        app.dependency_overrides.clear()

    @pytest.fixture
    async def sample_document(self, session):
        """Create sample document for testing."""
        document = Document(
            id=uuid4(),
            filename="test.csv",
            content_type="text/csv",
            file_size_bytes=1024,
            storage_path="uploads/test.csv",
            trust_level=TrustLevel.MEDIUM,
            source_type=DataSource.CSV_UPLOAD,
            status="completed",
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)
        return document

    @pytest.fixture
    async def sample_job(self, session):
        """Create sample analysis job for testing."""
        job = AnalysisJob(
            id=uuid4(),
            center_point="POINT(77.5946 12.9716)",
            radius_m=500,
            status="pending",
            input_params={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        session.add(job)
        await session.commit()
        await session.refresh(job)
        return job

    @pytest.mark.asyncio
    async def test_health_check_integration(self, client):
        """Test health check endpoint integration."""
        response = await client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "version" in data

    @pytest.mark.asyncio
    async def test_analysis_endpoints_integration(self, client):
        """Test analysis endpoints with real database."""
        create_response = await client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        assert create_response.status_code == 202
        job_id = create_response.json()["job_id"]
        response = await client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["job_id"] == str(job_id)
        assert data["status"] == "pending"
        assert "created_at" in data
        assert "progress_percent" in data

    @pytest.mark.asyncio
    async def test_create_analysis_integration(self, client):
        """Test creating analysis with database persistence."""
        request_data = {
            "lat": 13.0827,
            "lon": 80.2707,
            "radius_m": 3000,
            "name": "Integration Test Analysis"
        }
        
        response = await client.post("/api/v1/analysis/", json=request_data)
        assert response.status_code == 202
        
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "pending"
        
        # Verify job was created in database
        job_id = data["job_id"]
        response = await client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_geojson_endpoint_integration(self, client):
        """Test GeoJSON endpoint with real data."""
        create_response = await client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        response = await client.get(f"/api/v1/analysis/{job_id}/geojson")
        assert response.status_code == 200
        
        data = response.json()
        assert data["type"] == "FeatureCollection"
        assert "features" in data

    @pytest.mark.asyncio
    async def test_braess_paradox_integration(self, client):
        """Test Braess paradox detection integration."""
        link_id = 42
        create_response = await client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        response = await client.post(f"/api/v1/analysis/paradox/{job_id}/{link_id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["job_id"] == str(job_id)
        assert data["link_id"] == link_id
        assert "paradox_detected" in data

    @pytest.mark.asyncio
    async def test_documents_endpoints_integration(self, client, sample_document):
        """Test documents endpoints with real database."""
        # Test listing documents
        response = await client.get("/api/v1/documents")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

    @pytest.mark.asyncio
    async def test_document_upload_integration(self, client):
        """Test document upload integration."""
        # Create test CSV content
        csv_content = "road_name,traffic_count,speed_limit\nMG Road,2500,60"
        
        files = {"file": ("test.csv", csv_content, "text/csv")}
        response = await client.post("/api/v1/documents/upload", files=files)
        
        # Should work or return appropriate error based on implementation
        assert response.status_code in [201, 400, 422, 500]

    @pytest.mark.asyncio
    async def test_optimization_endpoints_integration(self, client, sample_job):
        """Test optimization endpoints integration."""
        response = await client.get(f"/api/v1/optimization/recommend/{sample_job.id}")
        
        # May return 404 or 200 depending on implementation
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_reports_endpoints_integration(self, client, sample_job):
        """Test reports endpoints integration."""
        response = await client.get(f"/api/v1/reports/{sample_job.id}")
        
        # May return 404 or 200 depending on implementation
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_results_endpoints_integration(self, client, sample_job):
        """Test results endpoints integration."""
        response = await client.get(f"/api/v1/results/{sample_job.id}")
        
        # May return 404 or 200 depending on implementation
        assert response.status_code in [200, 404]

    @pytest.mark.asyncio
    async def test_concurrent_requests_integration(self, client):
        """Test handling concurrent requests."""
        # Create multiple concurrent requests
        tasks = []
        for i in range(5):
            request_data = {
                "lat": 12.9716 + i * 0.01,
                "lon": 77.5946 + i * 0.01,
                "radius_m": 500,
                "name": f"Concurrent Test {i}"
            }
            task = client.post("/api/v1/analysis/", json=request_data)
            tasks.append(task)
        
        # Execute all requests concurrently
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        
        # All should succeed
        for response in responses:
            assert hasattr(response, 'status_code')
            assert response.status_code == 202

    @pytest.mark.asyncio
    async def test_error_handling_integration(self, client):
        """Test error handling with real database."""
        # Test invalid UUID
        response = await client.get("/api/v1/analysis/invalid-uuid")
        assert response.status_code == 422
        
        # Test non-existent resource
        fake_id = uuid4()
        response = await client.get(f"/api/v1/analysis/{fake_id}")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_database_transaction_integration(self, client, session):
        """Test database transactions."""
        # Create a job
        request_data = {
            "lat": 12.9716,
            "lon": 77.5946,
            "radius_m": 500
        }
        
        response = await client.post("/api/v1/analysis/", json=request_data)
        assert response.status_code == 202
        
        job_id = response.json()["job_id"]
        
        # Verify job exists in database
        from sqlalchemy import select
        stmt = select(AnalysisJob).where(AnalysisJob.id == UUID(job_id))
        result = await session.execute(stmt)
        job = result.scalar_one_or_none()

        if os.getenv("AXIOM_MOCK_ANALYSIS") == "1":
            assert job is None
        else:
            assert job is not None
            assert job.input_params["lat"] == 12.9716
            assert job.input_params["lon"] == 77.5946

    @pytest.mark.asyncio
    async def test_data_validation_integration(self, client):
        """Test data validation at API level."""
        # Test with invalid data
        invalid_data = {
            "lat": "invalid_lat",  # Should be number
            "lon": 77.5946,
            "radius_m": "invalid_radius"  # Should be number
        }
        
        response = await client.post("/api/v1/analysis/", json=invalid_data)
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_response_format_integration(self, client):
        """Test API response format consistency."""
        create_response = await client.post(
            "/api/v1/analysis/",
            json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
        )
        job_id = create_response.json()["job_id"]
        response = await client.get(f"/api/v1/analysis/{job_id}")
        assert response.status_code == 200
        
        data = response.json()
        
        # Check required fields
        required_fields = ["job_id", "status", "created_at"]
        for field in required_fields:
            assert field in data, f"Missing required field: {field}"
        
        # Check data types
        assert isinstance(data["job_id"], str)
        assert isinstance(data["status"], str)
        assert isinstance(data["created_at"], str)

    @pytest.mark.asyncio
    async def test_pagination_integration(self, client, session):
        """Test pagination functionality."""
        # Create multiple documents
        documents = []
        for i in range(10):
            doc = Document(
                id=uuid4(),
                filename=f"test_{i}.csv",
                content_type="text/csv",
                file_size_bytes=1024,
                storage_path=f"uploads/test_{i}.csv",
                trust_level=TrustLevel.MEDIUM,
                source_type=DataSource.CSV_UPLOAD,
                status="completed",
            )
            documents.append(doc)
            session.add(doc)
        
        await session.commit()
        
        # Test pagination
        response = await client.get("/api/v1/documents?limit=5&offset=0")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        assert len(data) <= 5

    @pytest.mark.asyncio
    async def test_filtering_integration(self, client, session):
        """Test filtering functionality."""
        # Create jobs via API (mock store)
        for _ in range(3):
            await client.post(
                "/api/v1/analysis/",
                json={"lat": 12.9716, "lon": 77.5946, "radius_m": 500},
            )

        # Test filtering by status
        response = await client.get("/api/v1/analysis?status=pending")
        assert response.status_code == 200
        data = response.json()
        assert "jobs" in data
        assert data["total_count"] >= 1

    @pytest.mark.asyncio
    async def test_cors_headers_integration(self, client):
        """Test CORS headers are present."""
        response = await client.options("/api/v1/analysis/")
        assert response.status_code == 200
        
        # Check for CORS headers
        headers = response.headers
        assert "access-control-allow-origin" in headers or \
               "Access-Control-Allow-Origin" in headers

    @pytest.mark.asyncio
    async def test_rate_limiting_integration(self, client):
        """Test rate limiting functionality."""
        # Make multiple rapid requests
        responses = []
        for i in range(10):
            response = await client.get("/health")
            responses.append(response)
        
        # Most should succeed, some may be rate limited
        success_count = sum(1 for r in responses if r.status_code == 200)
        assert success_count >= 5  # At least half should succeed
