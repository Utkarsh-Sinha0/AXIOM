"""
Tests for Cache Service.

TASK-4.6 validation tests.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.infrastructure.cache.redis import CacheService


class TestCacheService:
    """Test CacheService class."""
    
    def test_osm_key_generation(self):
        """Test OSM cache key format."""
        key = CacheService.osm_key(lat=12.9172, lon=77.6412, radius_m=500)
        
        assert key.startswith("osm:")
        assert "12.917" in key  # Rounded to 3 decimals
        assert "77.641" in key
        assert "2500" in key
    
    def test_osm_key_rounding(self):
        """Test that nearby coordinates produce same key."""
        # These should round to the same key
        key1 = CacheService.osm_key(lat=12.91721, lon=77.64123, radius_m=500)
        key2 = CacheService.osm_key(lat=12.91729, lon=77.64127, radius_m=500)
        
        assert key1 == key2
    
    def test_osm_key_different_radius(self):
        """Test that different radii produce different keys."""
        key1 = CacheService.osm_key(lat=12.9172, lon=77.6412, radius_m=500)
        key2 = CacheService.osm_key(lat=12.9172, lon=77.6412, radius_m=1000)
        
        assert key1 != key2
    
    @pytest.mark.asyncio
    async def test_set_get_string(self):
        """Test basic set/get operations with mocked Redis."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value="test_value")
        mock_redis.setex = AsyncMock()
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        # Test set
        await cache.set("test_key", "test_value", ttl=60)
        mock_redis.setex.assert_called_once_with("test_key", 60, "test_value")
        
        # Test get
        result = await cache.get("test_key")
        assert result == "test_value"
    
    @pytest.mark.asyncio
    async def test_set_get_json(self):
        """Test JSON set/get operations."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value='{"key": "value"}')
        mock_redis.setex = AsyncMock()
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        # Test get_json
        result = await cache.get_json("test_key")
        assert result == {"key": "value"}
    
    @pytest.mark.asyncio
    async def test_get_json_invalid(self):
        """Test handling of invalid JSON."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value="not valid json")
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        result = await cache.get_json("test_key")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_osm_cache_operations(self):
        """Test OSM-specific cache operations."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        mock_redis.setex = AsyncMock()
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        # Cache miss
        result = await cache.get_osm(lat=12.9172, lon=77.6412, radius_m=500)
        assert result is None
        
        # Set OSM data
        osm_data = {"elements": [{"type": "node", "id": 1}]}
        await cache.set_osm(
            lat=12.9172,
            lon=77.6412,
            radius_m=500,
            data=osm_data,
            ttl=86400,
        )
        
        mock_redis.setex.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_rate_limit_check(self):
        """Test rate limiting operations."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.expire = AsyncMock()
        mock_redis.ttl = AsyncMock(return_value=60)
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        # First request should be allowed
        allowed, count, retry_after = await cache.rate_limit_check(
            identifier="127.0.0.1",
            max_requests=10,
            window_sec=60,
        )
        
        assert allowed
        assert count == 1
        assert retry_after == 0
    
    @pytest.mark.asyncio
    async def test_rate_limit_exceeded(self):
        """Test rate limit exceeded scenario."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.incr = AsyncMock(return_value=11)  # Over limit
        mock_redis.ttl = AsyncMock(return_value=30)
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        allowed, count, retry_after = await cache.rate_limit_check(
            identifier="127.0.0.1",
            max_requests=10,
            window_sec=60,
        )
        
        assert not allowed
        assert count == 11
        assert retry_after == 30
    
    @pytest.mark.asyncio
    async def test_health_check_success(self):
        """Test successful health check."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.ping = AsyncMock(return_value=True)
        
        cache._redis = mock_redis
        
        result = await cache.health_check()
        assert result is True
    
    @pytest.mark.asyncio
    async def test_health_check_failure(self):
        """Test failed health check."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.ping = AsyncMock(side_effect=Exception("Connection refused"))
        
        cache._redis = mock_redis
        
        result = await cache.health_check()
        assert result is False
    
    @pytest.mark.asyncio
    async def test_publish(self):
        """Test Redis pub/sub publish."""
        cache = CacheService()
        
        mock_redis = AsyncMock()
        mock_redis.publish = AsyncMock()
        mock_redis.ping = AsyncMock()
        
        cache._redis = mock_redis
        
        await cache.publish("test:channel", {"message": "hello"})
        
        mock_redis.publish.assert_called_once()
        call_args = mock_redis.publish.call_args
        assert call_args[0][0] == "test:channel"


class TestCacheContextManager:
    """Test cache context manager."""
    
    @pytest.mark.asyncio
    async def test_context_manager(self):
        """Test async context manager."""
        with patch("redis.asyncio.from_url") as mock_from_url:
            mock_redis = AsyncMock()
            mock_redis.ping = AsyncMock()
            mock_redis.aclose = AsyncMock()
            mock_from_url.return_value = mock_redis
            
            async with CacheService() as cache:
                assert cache._redis is not None

