"""
Tests for Analysis API Endpoints.

TASK-2.3 and TASK-2.4 validation tests.
"""

import pytest
from httpx import AsyncClient, ASGITransport
from uuid import uuid4

from app.main import app
from app.infrastructure.database.models.jobs import AnalysisJob


class TestCreateAnalysisEndpoint:
    """Tests for POST /api/v1/analysis endpoint (TASK-2.3)."""

    @pytest.mark.asyncio
    async def test_create_analysis_success(self, session):
        """
        Test successful analysis creation.
        
        Acceptance Criteria:
        - [ ] Returns 202 Accepted with job_id
        - [ ] Stores job in database
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 500,
                },
            )
        
        assert response.status_code == 202
        data = response.json()
        
        assert "job_id" in data
        assert data["status"] == "pending"
        assert "created_at" in data
        assert "estimated_duration_sec" in data

    @pytest.mark.asyncio
    async def test_create_analysis_invalid_lat(self):
        """
        Test validation of latitude.
        
        Acceptance Criteria:
        - [ ] Validates lat range (-90 to 90)
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 999,  # Invalid latitude
                    "lon": 77.6412,
                    "radius_m": 500,
                },
            )
        
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_create_analysis_invalid_lon(self):
        """Test validation of longitude."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 999,  # Invalid longitude
                    "radius_m": 500,
                },
            )
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_analysis_invalid_radius_too_small(self):
        """
        Test validation of radius minimum.
        
        Acceptance Criteria:
        - [ ] Validates radius_m range (50-1500)
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 10,  # Too small
                },
            )
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_analysis_invalid_radius_too_large(self):
        """Test validation of radius maximum."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 10000,  # Too large
                },
            )
        
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_analysis_default_radius(self):
        """Test that default radius is applied."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    # radius_m not provided, should use default
                },
            )
        
        assert response.status_code == 202

    @pytest.mark.asyncio
    async def test_create_analysis_with_improvement_link(self):
        """Test creating analysis with proposed improvement link."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 500,
                    "proposed_improvement_link_id": 42,
                },
            )
        
        assert response.status_code == 202


class TestGetAnalysisStatusEndpoint:
    """Tests for GET /api/v1/analysis/{job_id} endpoint (TASK-2.4)."""

    @pytest.mark.asyncio
    async def test_get_analysis_status(self):
        """
        Test getting analysis status.
        
        Acceptance Criteria:
        - [ ] Returns job status with current_stage
        - [ ] Calculates progress_percent based on stage
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # First create a job
            create_response = await client.post(
                "/api/v1/analysis",
                json={
                    "lat": 12.9172,
                    "lon": 77.6412,
                    "radius_m": 500,
                },
            )
            job_id = create_response.json()["job_id"]
            
            # Then get its status
            response = await client.get(f"/api/v1/analysis/{job_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["job_id"] == job_id
        assert data["status"] in ["pending", "running", "completed", "failed"]
        assert "progress_percent" in data
        assert 0 <= data["progress_percent"] <= 100

    @pytest.mark.asyncio
    async def test_get_analysis_not_found(self):
        """
        Test getting non-existent analysis.
        
        Acceptance Criteria:
        - [ ] Returns 404 for non-existent job
        """
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            fake_id = "00000000-0000-0000-0000-000000000000"
            response = await client.get(f"/api/v1/analysis/{fake_id}")
        
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    @pytest.mark.asyncio
    async def test_get_analysis_invalid_uuid(self):
        """Test getting analysis with invalid UUID format."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/analysis/not-a-uuid")
        
        assert response.status_code == 422


class TestCancelAnalysisEndpoint:
    """Tests for DELETE /api/v1/analysis/{job_id} endpoint."""

    @pytest.mark.asyncio
    async def test_cancel_pending_job(self):
        """Test cancelling a pending job."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Create a job
            create_response = await client.post(
                "/api/v1/analysis",
                json={"lat": 12.9172, "lon": 77.6412, "radius_m": 500},
            )
            job_id = create_response.json()["job_id"]
            
            # Cancel it
            response = await client.delete(f"/api/v1/analysis/{job_id}")
        
        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_cancel_not_found(self):
        """Test cancelling non-existent job."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            fake_id = "00000000-0000-0000-0000-000000000000"
            response = await client.delete(f"/api/v1/analysis/{fake_id}")
        
        assert response.status_code == 404
