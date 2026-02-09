"""
Tests for WebSocket Manager Service.

TASK-8.2: WebSocket Manager validation.
"""

import asyncio
from datetime import datetime
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from starlette.websockets import WebSocketState

from app.application.services.websocket_manager import (
    WebSocketManager,
    ConnectionInfo,
    get_websocket_manager,
)


class TestConnectionInfo:
    """Tests for ConnectionInfo dataclass."""
    
    def test_connection_info_defaults(self):
        """Test ConnectionInfo has proper defaults."""
        mock_ws = MagicMock()
        info = ConnectionInfo(websocket=mock_ws)
        
        assert info.websocket is mock_ws
        assert info.messages_sent == 0
        assert info.connected_at is not None
        assert info.last_heartbeat is not None


class TestWebSocketManager:
    """Tests for WebSocketManager."""
    
    @pytest.fixture
    def manager(self):
        """Create a fresh WebSocketManager."""
        return WebSocketManager()
    
    @pytest.fixture
    def mock_websocket(self):
        """Create a mock WebSocket."""
        mock = AsyncMock()
        mock.client_state = WebSocketState.CONNECTED
        mock.send_json = AsyncMock()
        mock.close = AsyncMock()
        return mock
    
    @pytest.fixture
    def job_id(self):
        """Create a test job ID."""
        return uuid4()
    
    @pytest.mark.asyncio
    async def test_connect(self, manager, mock_websocket, job_id):
        """Test connecting a WebSocket."""
        await manager.connect(job_id, mock_websocket)
        
        assert manager.is_connected(job_id)
        assert manager.get_connection_count(job_id) == 1
    
    @pytest.mark.asyncio
    async def test_connect_multiple(self, manager, job_id):
        """Test connecting multiple WebSockets to same job."""
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        
        await manager.connect(job_id, ws1)
        await manager.connect(job_id, ws2)
        
        assert manager.get_connection_count(job_id) == 2
    
    @pytest.mark.asyncio
    async def test_disconnect(self, manager, mock_websocket, job_id):
        """Test disconnecting a WebSocket."""
        await manager.connect(job_id, mock_websocket)
        await manager.disconnect(job_id, mock_websocket)
        
        assert not manager.is_connected(job_id)
        assert manager.get_connection_count(job_id) == 0
    
    @pytest.mark.asyncio
    async def test_disconnect_partial(self, manager, job_id):
        """Test disconnecting one of multiple WebSockets."""
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        
        await manager.connect(job_id, ws1)
        await manager.connect(job_id, ws2)
        await manager.disconnect(job_id, ws1)
        
        assert manager.is_connected(job_id)
        assert manager.get_connection_count(job_id) == 1
    
    @pytest.mark.asyncio
    async def test_broadcast(self, manager, mock_websocket, job_id):
        """Test broadcasting a message to all connections."""
        await manager.connect(job_id, mock_websocket)
        
        message = {"type": "thought", "text": "test"}
        sent = await manager.broadcast(job_id, message)
        
        assert sent == 1
        mock_websocket.send_json.assert_called_once_with(message)
    
    @pytest.mark.asyncio
    async def test_broadcast_multiple(self, manager, job_id):
        """Test broadcasting to multiple connections."""
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws1.send_json = AsyncMock()
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        ws2.send_json = AsyncMock()
        
        await manager.connect(job_id, ws1)
        await manager.connect(job_id, ws2)
        
        message = {"type": "test"}
        sent = await manager.broadcast(job_id, message)
        
        assert sent == 2
        ws1.send_json.assert_called_once_with(message)
        ws2.send_json.assert_called_once_with(message)
    
    @pytest.mark.asyncio
    async def test_broadcast_no_connections(self, manager, job_id):
        """Test broadcasting to a job with no connections."""
        message = {"type": "test"}
        sent = await manager.broadcast(job_id, message)
        
        assert sent == 0
    
    @pytest.mark.asyncio
    async def test_broadcast_handles_disconnected(self, manager, job_id):
        """Test that broadcast handles disconnected clients."""
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws1.send_json = AsyncMock()
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.DISCONNECTED  # Already disconnected
        
        await manager.connect(job_id, ws1)
        await manager.connect(job_id, ws2)
        
        sent = await manager.broadcast(job_id, {"type": "test"})
        
        assert sent == 1
        # Disconnected client should be removed
        assert manager.get_connection_count(job_id) == 1
    
    @pytest.mark.asyncio
    async def test_broadcast_handles_send_error(self, manager, job_id):
        """Test that broadcast handles send errors."""
        ws = AsyncMock()
        ws.client_state = WebSocketState.CONNECTED
        ws.send_json = AsyncMock(side_effect=Exception("Send failed"))
        
        await manager.connect(job_id, ws)
        
        sent = await manager.broadcast(job_id, {"type": "test"})
        
        assert sent == 0
        # Failed client should be removed
        assert manager.get_connection_count(job_id) == 0
    
    @pytest.mark.asyncio
    async def test_send_to_websocket(self, manager, mock_websocket, job_id):
        """Test sending to a specific WebSocket."""
        result = await manager.send_to_websocket(mock_websocket, {"type": "test"})
        
        assert result is True
        mock_websocket.send_json.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_send_to_websocket_disconnected(self, manager):
        """Test sending to a disconnected WebSocket."""
        ws = AsyncMock()
        ws.client_state = WebSocketState.DISCONNECTED
        
        result = await manager.send_to_websocket(ws, {"type": "test"})
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_close_job_connections(self, manager, job_id):
        """Test closing all connections for a job."""
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws1.close = AsyncMock()
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        ws2.close = AsyncMock()
        
        await manager.connect(job_id, ws1)
        await manager.connect(job_id, ws2)
        
        await manager.close_job_connections(job_id, code=1000, reason="Done")
        
        ws1.close.assert_called_once_with(code=1000, reason="Done")
        ws2.close.assert_called_once_with(code=1000, reason="Done")
        assert not manager.is_connected(job_id)
    
    @pytest.mark.asyncio
    async def test_get_total_connections(self, manager):
        """Test getting total connection count."""
        job1 = uuid4()
        job2 = uuid4()
        
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        ws3 = AsyncMock()
        ws3.client_state = WebSocketState.CONNECTED
        
        await manager.connect(job1, ws1)
        await manager.connect(job1, ws2)
        await manager.connect(job2, ws3)
        
        assert manager.get_total_connections() == 3
    
    @pytest.mark.asyncio
    async def test_get_active_jobs(self, manager):
        """Test getting list of active jobs."""
        job1 = uuid4()
        job2 = uuid4()
        
        ws1 = AsyncMock()
        ws1.client_state = WebSocketState.CONNECTED
        ws2 = AsyncMock()
        ws2.client_state = WebSocketState.CONNECTED
        
        await manager.connect(job1, ws1)
        await manager.connect(job2, ws2)
        
        active = manager.get_active_jobs()
        
        assert len(active) == 2
        assert job1 in active
        assert job2 in active
    
    @pytest.mark.asyncio
    async def test_update_heartbeat(self, manager, mock_websocket, job_id):
        """Test updating connection heartbeat."""
        await manager.connect(job_id, mock_websocket)
        
        # Get initial heartbeat
        initial = manager._connections[job_id][mock_websocket].last_heartbeat
        
        await asyncio.sleep(0.01)
        await manager.update_heartbeat(job_id, mock_websocket)
        
        updated = manager._connections[job_id][mock_websocket].last_heartbeat
        assert updated > initial
    
    @pytest.mark.asyncio
    async def test_get_connection_stats(self, manager, mock_websocket, job_id):
        """Test getting connection statistics."""
        await manager.connect(job_id, mock_websocket)
        
        stats = manager.get_connection_stats(job_id)
        
        assert stats is not None
        assert stats["connection_count"] == 1
        assert stats["total_messages_sent"] == 0
        assert "oldest_connection" in stats
        assert "newest_connection" in stats
    
    @pytest.mark.asyncio
    async def test_get_connection_stats_no_connections(self, manager, job_id):
        """Test getting stats for a job with no connections."""
        stats = manager.get_connection_stats(job_id)
        assert stats is None


class TestGlobalWebSocketManager:
    """Tests for global WebSocket manager."""
    
    def test_get_websocket_manager_singleton(self):
        """Test that get_websocket_manager returns a singleton."""
        manager1 = get_websocket_manager()
        manager2 = get_websocket_manager()
        
        assert manager1 is manager2

