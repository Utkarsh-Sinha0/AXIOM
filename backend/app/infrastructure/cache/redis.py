"""
AXIOM Urban V2.0 - Cache Service

Redis-based caching for OSM data and other frequently accessed resources.
"""

import json
import logging
from typing import Any

import redis.asyncio as redis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


class CacheService:
    """
    Async Redis cache service for AXIOM Urban.
    
    Provides caching for:
    - OSM Overpass responses (24 hour TTL)
    - Rate limiting counters
    - General key-value storage
    
    Usage:
        cache = CacheService()
        await cache.connect()
        
        await cache.set("key", "value", ttl=3600)
        value = await cache.get("key")
        
        await cache.close()
    """
    
    def __init__(self, url: str | None = None):
        self.url = url or settings.redis_url
        self._redis: redis.Redis | None = None
    
    async def connect(self) -> None:
        """Connect to Redis."""
        if self._redis is None:
            self._redis = redis.from_url(
                self.url,
                encoding="utf-8",
                decode_responses=True,
            )
            # Test connection
            await self._redis.ping()
            logger.info("Connected to Redis")
    
    async def close(self) -> None:
        """Close Redis connection."""
        if self._redis:
            await self._redis.aclose()
            self._redis = None
    
    async def _get_redis(self) -> redis.Redis:
        """Get Redis connection, connecting if necessary."""
        if self._redis is None:
            await self.connect()
        return self._redis  # type: ignore
    
    # General key-value operations
    
    async def get(self, key: str) -> str | None:
        """Get a string value."""
        r = await self._get_redis()
        return await r.get(key)
    
    async def set(
        self,
        key: str,
        value: str,
        ttl: int | None = None,
    ) -> None:
        """Set a string value with optional TTL in seconds."""
        r = await self._get_redis()
        if ttl:
            await r.setex(key, ttl, value)
        else:
            await r.set(key, value)
    
    async def delete(self, key: str) -> None:
        """Delete a key."""
        r = await self._get_redis()
        await r.delete(key)
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists."""
        r = await self._get_redis()
        return await r.exists(key) > 0
    
    # JSON operations
    
    async def get_json(self, key: str) -> dict[str, Any] | list | None:
        """Get a JSON value."""
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON in cache key: {key}")
                return None
        return None
    
    async def set_json(
        self,
        key: str,
        value: dict[str, Any] | list,
        ttl: int | None = None,
    ) -> None:
        """Set a JSON value with optional TTL in seconds."""
        json_str = json.dumps(value)
        await self.set(key, json_str, ttl)
    
    # OSM-specific operations
    
    @staticmethod
    def osm_key(
        lat: float,
        lon: float,
        radius_m: int,
        filter_key: str | None = None,
    ) -> str:
        """
        Generate cache key for OSM data.
        
        Rounds coordinates to 3 decimal places (~111m precision)
        to allow for some coordinate drift while maintaining cache hits.
        """
        lat_rounded = round(lat, 3)
        lon_rounded = round(lon, 3)
        filter_part = (filter_key or "default").replace(" ", "_")
        return f"osm:{lat_rounded}:{lon_rounded}:{radius_m}:{filter_part}"
    
    async def get_osm(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        filter_key: str | None = None,
    ) -> dict[str, Any] | None:
        """
        Get cached OSM data for a location.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius in meters
        
        Returns:
            Cached Overpass response or None if not cached
        """
        key = self.osm_key(lat, lon, radius_m, filter_key)
        data = await self.get_json(key)
        
        if data:
            logger.info(f"OSM cache hit for {key}")
        else:
            logger.info(f"OSM cache miss for {key}")
        
        return data  # type: ignore
    
    async def set_osm(
        self,
        lat: float,
        lon: float,
        radius_m: int,
        data: dict[str, Any],
        ttl: int = 86400,  # 24 hours default
        filter_key: str | None = None,
    ) -> None:
        """
        Cache OSM data for a location.
        
        Args:
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius in meters
            data: Overpass response data
            ttl: Time to live in seconds (default 24 hours)
        """
        key = self.osm_key(lat, lon, radius_m, filter_key)
        await self.set_json(key, data, ttl)
        logger.info(f"Cached OSM data for {key}, TTL={ttl}s")
    
    # Rate limiting operations
    
    async def rate_limit_check(
        self,
        identifier: str,
        max_requests: int,
        window_sec: int,
    ) -> tuple[bool, int, int]:
        """
        Check rate limit for an identifier (e.g., IP address).
        
        Uses a sliding window counter algorithm.
        
        Args:
            identifier: Unique identifier (e.g., IP address)
            max_requests: Maximum requests allowed in window
            window_sec: Window size in seconds
        
        Returns:
            Tuple of (allowed, current_count, retry_after_sec)
        """
        r = await self._get_redis()
        key = f"rate:{identifier}"
        
        # Increment counter
        current = await r.incr(key)
        
        # Set expiry on first request
        if current == 1:
            await r.expire(key, window_sec)
        
        # Get TTL for retry-after
        ttl = await r.ttl(key)
        ttl = max(0, ttl)
        
        allowed = current <= max_requests
        
        return (allowed, current, ttl if not allowed else 0)
    
    # Pub/Sub operations for WebSocket
    
    async def publish(self, channel: str, message: dict[str, Any]) -> None:
        """Publish a message to a Redis channel."""
        r = await self._get_redis()
        await r.publish(channel, json.dumps(message))
    
    async def subscribe(self, channel: str):
        """
        Subscribe to a Redis channel.
        
        Returns an async iterator that yields messages.
        """
        r = await self._get_redis()
        pubsub = r.pubsub()
        await pubsub.subscribe(channel)
        return pubsub
    
    # Info / Health

    async def get_info(self) -> dict[str, Any]:
        """Return Redis INFO as a dict (for monitoring dashboards)."""
        r = await self._get_redis()
        return await r.info()  # type: ignore

    async def health_check(self) -> bool:
        """Check if Redis is healthy."""
        try:
            r = await self._get_redis()
            await r.ping()
            return True
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            return False
    
    # Context manager
    
    async def __aenter__(self) -> "CacheService":
        await self.connect()
        return self
    
    async def __aexit__(self, *args) -> None:
        await self.close()


# Global cache instance
_cache: CacheService | None = None


async def get_cache() -> CacheService:
    """Get or create the global cache instance."""
    global _cache
    if _cache is None:
        _cache = CacheService()
        await _cache.connect()
    return _cache


async def close_cache() -> None:
    """Close the global cache instance."""
    global _cache
    if _cache:
        await _cache.close()
        _cache = None
