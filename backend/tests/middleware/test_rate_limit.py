"""
Tests for Rate Limiting Middleware.

TASK-2.7 validation tests.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport

from fastapi import FastAPI
from app.middleware.rate_limit import RateLimitMiddleware


def create_test_app(max_requests: int = 10, window_sec: int = 60, allowlist=None):
    """Create a test FastAPI app with rate limiting."""
    app = FastAPI()
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=max_requests,
        window_sec=window_sec,
        allowlist=allowlist if allowlist is not None else [],
    )
    
    @app.get("/test")
    async def test_endpoint():
        return {"message": "ok"}
    
    @app.post("/api/v1/analysis")
    async def analysis_endpoint():
        return {"job_id": "test"}
    
    @app.get("/api/v1/health")
    async def health_endpoint():
        return {"status": "healthy"}
    
    return app


class TestRateLimitMiddleware:
    """Tests for RateLimitMiddleware."""

    @pytest.mark.asyncio
    async def test_request_allowed_under_limit(self):
        """
        Test that requests under limit are allowed.
        
        Acceptance Criteria:
        - [ ] Counts requests per IP per minute
        """
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            mock_cache.rate_limit_check = AsyncMock(return_value=(True, 1, 0))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/test")
        
        assert response.status_code == 200
        assert "X-RateLimit-Limit" in response.headers
        assert response.headers["X-RateLimit-Limit"] == "10"

    @pytest.mark.asyncio
    async def test_rate_limit_exceeded(self):
        """
        Test 429 response when rate limit exceeded.
        
        Acceptance Criteria:
        - [ ] Returns 429 with retry_after_sec when exceeded
        """
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            # Return rate limit exceeded (11 requests, 30 seconds retry)
            mock_cache.rate_limit_check = AsyncMock(return_value=(False, 11, 30))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.post("/api/v1/analysis")
        
        assert response.status_code == 429
        data = response.json()
        assert "retry_after_sec" in data
        assert data["retry_after_sec"] == 30
        assert "Retry-After" in response.headers
        assert response.headers["Retry-After"] == "30"

    @pytest.mark.asyncio
    async def test_rate_limit_uses_redis(self):
        """
        Test that rate limiting uses Redis for distributed state.
        
        Acceptance Criteria:
        - [ ] Uses Redis for distributed state
        """
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            mock_cache.rate_limit_check = AsyncMock(return_value=(True, 5, 0))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                await client.get("/test")
            
            # Verify Redis was called
            mock_cache.rate_limit_check.assert_called_once()
            call_args = mock_cache.rate_limit_check.call_args
            assert call_args.kwargs["max_requests"] == 10
            assert call_args.kwargs["window_sec"] == 60

    @pytest.mark.asyncio
    async def test_health_endpoint_excluded(self):
        """Test that health endpoints are excluded from rate limiting."""
        app = create_test_app(max_requests=1)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            mock_cache.rate_limit_check = AsyncMock(return_value=(True, 1, 0))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                # Health endpoint should not be rate limited
                response = await client.get("/api/v1/health")
        
        assert response.status_code == 200
        # Rate limit check should NOT have been called for health
        mock_cache.rate_limit_check.assert_not_called()

    @pytest.mark.asyncio
    async def test_x_forwarded_for_header(self):
        """Test that X-Forwarded-For header is used for IP detection."""
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            mock_cache.rate_limit_check = AsyncMock(return_value=(True, 1, 0))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get(
                    "/test",
                    headers={"X-Forwarded-For": "192.168.1.100, 10.0.0.1"},
                )
        
        assert response.status_code == 200
        
        # Verify the correct IP was used (first in X-Forwarded-For)
        call_args = mock_cache.rate_limit_check.call_args
        assert call_args.kwargs["identifier"] == "192.168.1.100"

    @pytest.mark.asyncio
    async def test_redis_failure_allows_request(self):
        """Test that Redis failure doesn't block requests (fail open)."""
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_get_cache.side_effect = Exception("Redis connection refused")
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/test")
        
        # Request should still succeed (fail open)
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_rate_limit_remaining_header(self):
        """Test that X-RateLimit-Remaining header is set correctly."""
        app = create_test_app(max_requests=10)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            # 7 requests used, 3 remaining
            mock_cache.rate_limit_check = AsyncMock(return_value=(True, 7, 0))
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/test")
        
        assert response.status_code == 200
        assert response.headers["X-RateLimit-Remaining"] == "3"


class TestRateLimitIntegration:
    """Integration tests simulating multiple requests."""

    @pytest.mark.asyncio
    async def test_multiple_requests_increment_count(self):
        """Test that multiple requests increment the count."""
        app = create_test_app(max_requests=5)
        
        request_count = [0]
        
        async def mock_rate_limit_check(identifier, max_requests, window_sec):
            request_count[0] += 1
            count = request_count[0]
            allowed = count <= max_requests
            retry = 0 if allowed else 30
            return (allowed, count, retry)
        
        with patch("app.middleware.rate_limit.get_cache") as mock_get_cache:
            mock_cache = AsyncMock()
            mock_cache.rate_limit_check = mock_rate_limit_check
            mock_get_cache.return_value = mock_cache
            
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                # Make 6 requests (should exceed limit of 5)
                responses = []
                for _ in range(6):
                    response = await client.get("/test")
                    responses.append(response)
        
        # First 5 should succeed
        assert all(r.status_code == 200 for r in responses[:5])
        
        # 6th should be rate limited
        assert responses[5].status_code == 429
