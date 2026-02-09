"""Compatibility re-export for app.services.cache"""
from app.infrastructure.cache.redis import CacheService, get_cache, close_cache

__all__ = ["CacheService", "get_cache", "close_cache"]
