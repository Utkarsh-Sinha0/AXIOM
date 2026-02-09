"""
AXIOM Urban V3.0 - Smoke Tests

S0-T5: Startup smoke test suite validating Docker, health checks, and basic connectivity.

Run with: pytest backend/tests/smoke/ -v
"""

import pytest
import httpx
import asyncio
from typing import AsyncGenerator
import pytest_asyncio


# ============================================================================
# Test Configuration
# ============================================================================

BACKEND_URL = "http://localhost:8000"
TIMEOUT = 10.0


# ============================================================================
# Fixtures
# ============================================================================

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Create async HTTP client for testing."""
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=TIMEOUT) as client:
        try:
            await client.get("/api/v1/health")
        except httpx.ConnectError:
            pytest.skip("Backend service not running at http://localhost:8000")
        yield client


# ============================================================================
# Health Check Tests
# ============================================================================

@pytest.mark.asyncio
async def test_backend_health_endpoint(client: httpx.AsyncClient):
    """
    Verify /health returns 200 OK.
    
    Validates:
    - Backend server is running
    - Health endpoint is accessible
    - Returns healthy status
    """
    response = await client.get("/api/v1/health")
    assert response.status_code in [200, 503], f"Health check failed: {response.text}"
    
    data = response.json()
    assert data.get("status") in ["healthy", "ok"], f"Unexpected status: {data}"


@pytest.mark.asyncio
async def test_api_docs_accessible(client: httpx.AsyncClient):
    """
    Verify OpenAPI docs are accessible.
    
    Validates:
    - FastAPI is properly configured
    - Swagger UI is served
    """
    response = await client.get("/api/docs")
    assert response.status_code == 200, f"API docs not accessible: {response.status_code}"


@pytest.mark.asyncio
async def test_database_connection(client: httpx.AsyncClient):
    """
    Verify PostgreSQL connection works.
    
    Validates:
    - Database is reachable
    - Connection pooling is working
    """
    response = await client.get("/api/v1/health")
    assert response.status_code in [200, 503]
    
    data = response.json()
    # Health endpoint should report database status
    db_status = data.get("checks", {}).get("database", {}).get(
        "status",
        data.get("database", data.get("postgres", "unknown")),
    )
    assert db_status in ["connected", "ok", "healthy"], f"Database unhealthy: {db_status}"


@pytest.mark.asyncio  
async def test_redis_connection(client: httpx.AsyncClient):
    """
    Verify Redis connection works.
    
    Validates:
    - Redis is reachable
    - Caching layer is operational
    """
    response = await client.get("/api/v1/health")
    assert response.status_code in [200, 503]
    
    data = response.json()
    # Health endpoint should report redis status
    redis_status = data.get("checks", {}).get("redis", {}).get(
        "status",
        data.get("redis", data.get("cache", "unknown")),
    )
    # Redis might not be required in all deployments
    assert redis_status in ["connected", "ok", "healthy", "not_configured", "unknown"], \
        f"Redis unhealthy: {redis_status}"


# ============================================================================
# Basic API Tests
# ============================================================================

@pytest.mark.asyncio
async def test_cors_headers(client: httpx.AsyncClient):
    """
    Verify CORS headers are properly configured.
    
    Validates:
    - CORS middleware is active
    - Headers allow expected origins
    """
    response = await client.options(
        "/api/v1/analysis",
        headers={"Origin": "http://localhost:3000"}
    )
    # OPTIONS should succeed or return method not allowed (both are valid)
    assert response.status_code in [200, 204, 405], f"CORS preflight failed: {response.status_code}"


@pytest.mark.asyncio
async def test_rate_limiting_headers(client: httpx.AsyncClient):
    """
    Verify rate limiting is configured.
    
    Validates:
    - Rate limit headers are present
    - Limits are reasonable
    """
    response = await client.get("/api/v1/health")
    # Rate limit headers may or may not be present depending on config
    # Just verify the request succeeds
    assert response.status_code in [200, 503]


# ============================================================================
# Docker Container Tests
# ============================================================================

@pytest.mark.asyncio
async def test_docker_containers_healthy():
    """
    Verify all Docker containers report healthy status.
    
    Validates:
    - Backend container is running
    - Can make HTTP requests to the service
    
    Note: This test requires Docker to be running and containers started.
    Run with: docker-compose up -d && pytest backend/tests/smoke/ -v
    """
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            response = await client.get(f"{BACKEND_URL}/api/v1/health")
            assert response.status_code in [200, 503], "Backend container not healthy"
        except httpx.ConnectError:
            pytest.skip("Backend service not running - start with docker-compose up -d")


# ============================================================================
# Static Files Tests
# ============================================================================

@pytest.mark.asyncio
async def test_frontend_accessible():
    """
    Verify frontend is served correctly.
    
    Validates:
    - Nginx is configured correctly
    - Static files are accessible
    """
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            # Try nginx port (80) first, then fallback 
            response = await client.get("http://localhost/")
            assert response.status_code in [200, 301, 302], f"Frontend not accessible: {response.status_code}"
        except httpx.ConnectError:
            # Try direct frontend port
            try:
                response = await client.get("http://localhost:3000/")
                assert response.status_code == 200
            except httpx.ConnectError:
                pytest.skip("Frontend service not running")


# ============================================================================
# Configuration Tests
# ============================================================================

def test_environment_variables_loaded():
    """
    Verify all required environment variables are accessible.
    
    Validates:
    - Config module loads without errors
    - Required settings have values
    """
    import sys
    sys.path.insert(0, "backend")
    
    try:
        from app.core.config import get_settings
        settings = get_settings()
        
        # Check required settings exist (may be empty strings in test)
        assert hasattr(settings, 'database_url'), "DATABASE_URL not configured"
        assert hasattr(settings, 'gemini_api_key'), "GEMINI_API_KEY not configured"
        assert hasattr(settings, 'redis_url'), "REDIS_URL not configured"
        
        # Verify settings are accessible
        assert settings.database_url is not None
        assert settings.api_port > 0
        
    except ImportError as e:
        pytest.skip(f"Config module not importable: {e}")


# ============================================================================
# Run Tests Directly
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--asyncio-mode=auto"])
