"""
Tests for Health API Endpoint.

TASK-2.6 validation tests.
"""

import pytest
from unittest.mock import AsyncMock, patch
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.interfaces.api.v1.endpoints.health import CheckResult


class TestHealthEndpoint:
    """Tests for GET /api/v1/health endpoint."""

    @pytest.mark.asyncio
    async def test_health_all_healthy(self):
        """
        Test health check when all dependencies are healthy.
        
        Acceptance Criteria:
        - [ ] Checks PostgreSQL connection
        - [ ] Checks Redis connection
        - [ ] Returns 200 if all healthy
        """
        with (
            patch(
                "app.interfaces.api.v1.endpoints.health.check_database",
                new=AsyncMock(return_value=CheckResult(status="connected")),
            ),
            patch(
                "app.interfaces.api.v1.endpoints.health.check_redis",
                new=AsyncMock(return_value=CheckResult(status="connected")),
            ),
            patch(
                "app.interfaces.api.v1.endpoints.health.check_physics_engine",
                new=AsyncMock(return_value=CheckResult(status="available")),
            ),
        ):
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "healthy"
        assert data["checks"]["database"]["status"] == "connected"
        assert data["checks"]["redis"]["status"] == "connected"
        assert "version" in data

    @pytest.mark.asyncio
    async def test_health_redis_unhealthy(self):
        """
        Test health check when Redis is unhealthy.
        
        Acceptance Criteria:
        - [ ] Returns 503 if any dependency unhealthy
        """
        with (
            patch(
                "app.interfaces.api.v1.endpoints.health.check_database",
                new=AsyncMock(return_value=CheckResult(status="connected")),
            ),
            patch(
                "app.interfaces.api.v1.endpoints.health.check_redis",
                new=AsyncMock(return_value=CheckResult(status="disconnected", error="Redis connection refused")),
            ),
            patch(
                "app.interfaces.api.v1.endpoints.health.check_physics_engine",
                new=AsyncMock(return_value=CheckResult(status="available")),
            ),
        ):
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/health")
        
        assert response.status_code == 503
        data = response.json()
        
        assert data["status"] == "unhealthy"
        assert data["checks"]["redis"]["status"] == "disconnected"

    @pytest.mark.asyncio
    async def test_liveness_check(self):
        """Test liveness probe endpoint."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/health/live")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"

    @pytest.mark.asyncio
    async def test_readiness_check_ready(self):
        """Test readiness probe when database is available."""
        with patch(
            "app.interfaces.api.v1.endpoints.health.check_database",
            new=AsyncMock(return_value=CheckResult(status="connected")),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/api/v1/health/ready")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
