"""Compatibility re-export for app.services.websocket_manager"""
from app.application.services.websocket_manager import (
    ConnectionInfo,
    WebSocketManager,
    get_websocket_manager,
)

__all__ = ["ConnectionInfo", "WebSocketManager", "get_websocket_manager"]
