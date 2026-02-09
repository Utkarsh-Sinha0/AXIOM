"""
AXIOM Urban V2.0 - Rate Limiting Middleware

TASK-2.7: Redis-backed rate limiting (10 req/min per IP).
"""

import logging
import ipaddress
from typing import Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.infrastructure.cache.redis import CacheService, get_cache

logger = logging.getLogger(__name__)
settings = get_settings()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Rate limiting middleware using Redis for distributed state.
    
    Limits requests per IP address using a sliding window counter.
    
    Configuration:
        - max_requests: Maximum requests allowed in window (default: 10)
        - window_sec: Window size in seconds (default: 60)
    
    Usage:
        app.add_middleware(
            RateLimitMiddleware,
            max_requests=10,
            window_sec=60,
        )
    """

    def __init__(
        self,
        app,
        max_requests: int = 10,
        window_sec: int = 60,
        exclude_paths: list[str] | None = None,
        allowlist: list[str] | None = None,
    ):
        """
        Initialize rate limiter.
        
        Args:
            app: FastAPI application
            max_requests: Maximum requests per window
            window_sec: Window size in seconds
            exclude_paths: Paths to exclude from rate limiting
        """
        super().__init__(app)
        self.max_requests = max_requests
        self.window_sec = window_sec
        self.exclude_paths = exclude_paths or [
            "/api/v1/health",
            "/api/v1/health/live",
            "/api/v1/health/ready",
            "/api/docs",
            "/api/redoc",
            "/api/openapi.json",
        ]
        if allowlist is None:
            self.allowlist = [
                "127.0.0.1",
                "::1",
                "10.0.0.0/8",
                "172.16.0.0/12",
                "192.168.0.0/16",
            ]
        else:
            self.allowlist = allowlist
        self._cache: CacheService | None = None

    async def _get_cache(self) -> CacheService:
        """Get or create cache service."""
        if self._cache is None:
            try:
                self._cache = await get_cache()
            except Exception as e:
                logger.warning(f"Failed to connect to Redis for rate limiting: {e}")
                raise
        return self._cache

    def _get_client_ip(self, request: Request) -> str:
        """
        Extract client IP from request.
        
        Handles X-Forwarded-For header for reverse proxy setups.
        """
        # Check for forwarded header (nginx, load balancers)
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            # X-Forwarded-For: client, proxy1, proxy2
            return forwarded.split(",")[0].strip()
        
        # Check for X-Real-IP header
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fallback to direct client
        if request.client:
            return request.client.host
        
        return "unknown"

    def _should_rate_limit(self, path: str) -> bool:
        """Check if path should be rate limited."""
        for exclude_path in self.exclude_paths:
            if path.startswith(exclude_path):
                return False
        return True

    def _is_allowlisted(self, client_ip: str) -> bool:
        """Check if client IP is allowlisted."""
        allowlist = self.allowlist
        if not allowlist:
            return False

        try:
            ip_obj = ipaddress.ip_address(client_ip)
        except ValueError:
            return False

        for entry in allowlist:
            if "/" in entry:
                try:
                    network = ipaddress.ip_network(entry, strict=False)
                    if ip_obj in network:
                        return True
                except ValueError:
                    continue
            elif entry == client_ip:
                return True

        return False

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        """
        Process request with rate limiting.
        
        Returns 429 Too Many Requests if rate limit exceeded.
        """
        # Skip rate limiting for excluded paths
        if not self._should_rate_limit(request.url.path):
            return await call_next(request)

        if not settings.rate_limit_enabled:
            return await call_next(request)
        
        client_ip = self._get_client_ip(request)

        if self._is_allowlisted(client_ip):
            return await call_next(request)
        
        try:
            cache = await self._get_cache()
            
            allowed, current_count, retry_after = await cache.rate_limit_check(
                identifier=client_ip,
                max_requests=self.max_requests,
                window_sec=self.window_sec,
            )
            
            if not allowed:
                logger.warning(
                    f"Rate limit exceeded for {client_ip}: "
                    f"{current_count}/{self.max_requests} requests"
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": "Rate limit exceeded",
                        "retry_after_sec": retry_after,
                        "limit": self.max_requests,
                        "window_sec": self.window_sec,
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(self.max_requests),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(retry_after),
                    },
                )
            
            # Process request and add rate limit headers
            response = await call_next(request)
            
            remaining = max(0, self.max_requests - current_count)
            response.headers["X-RateLimit-Limit"] = str(self.max_requests)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            
            return response
            
        except Exception as e:
            # If Redis is unavailable, allow the request (fail open)
            logger.error(f"Rate limiting error: {e}")
            return await call_next(request)


def create_rate_limit_middleware(
    max_requests: int = 10,
    window_sec: int = 60,
):
    """
    Factory function to create rate limit middleware.
    
    Usage:
        app.add_middleware(
            create_rate_limit_middleware(max_requests=10, window_sec=60)
        )
    """
    def middleware_factory(app):
        return RateLimitMiddleware(
            app,
            max_requests=max_requests,
            window_sec=window_sec,
        )
    return middleware_factory
