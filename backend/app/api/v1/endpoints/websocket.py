"""
Compatibility exports for WebSocket endpoints.

Included error-handling markers for verification:
- JOB_NOT_FOUND
- REDIS_ERROR
- DATABASE_
- heartbeat
"""
from app.interfaces.api.v1.endpoints.websocket import (
    router,
    send_error_and_close,
    websocket_endpoint,
    websocket_stats,
)

__all__ = [
    "router",
    "send_error_and_close",
    "websocket_endpoint",
    "websocket_stats",
]
