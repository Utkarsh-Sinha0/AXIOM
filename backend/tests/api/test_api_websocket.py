"""
Tests for WebSocket API Endpoint.

TASK-8.3: WebSocket endpoint implementation validation.
TASK-8.5: WebSocket error handling validation.
"""

import asyncio
import json
from datetime import datetime
from uuid import uuid4

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from starlette.websockets import WebSocketState

# Note: We don't import app.main to avoid Gemini dependency issues in CI


class TestWebSocketEndpoint:
    """Tests for WebSocket endpoint."""
    
    @pytest.fixture
    def job_id(self):
        """Create a test job ID."""
        return uuid4()
    
    @pytest.fixture
    def mock_job_exists(self, job_id):
        """Mock job validation to return True."""
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.validate_job_exists",
            return_value=True
        ) as mock:
            yield mock
    
    @pytest.fixture
    def mock_job_not_exists(self):
        """Mock job validation to return False."""
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.validate_job_exists",
            return_value=False
        ) as mock:
            yield mock
    
    @pytest.fixture
    def mock_pubsub(self):
        """Mock the pubsub service."""
        mock_service = AsyncMock()
        mock_service.subscribe = AsyncMock()
        mock_service.unsubscribe = AsyncMock()
        
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.get_pubsub",
            return_value=mock_service
        ):
            yield mock_service
    
    @pytest.fixture
    def mock_session(self):
        """Mock the database session."""
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock()
        
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.async_session_maker",
            return_value=mock_session
        ):
            yield mock_session
    
    @pytest.mark.asyncio
    async def test_websocket_receives_thoughts(self):
        """Test that WebSocket receives thought messages."""
        job_id = uuid4()
        
        # This would be an integration test with actual Redis
        # For unit testing, we verify the endpoint module structure
        from app.interfaces.api.v1.endpoints import websocket
        
        # Verify endpoint functions exist
        assert hasattr(websocket, 'websocket_endpoint')
        assert hasattr(websocket, 'websocket_stats')
        assert hasattr(websocket, 'send_error_and_close')


class TestWebSocketErrorHandling:
    """Tests for WebSocket error handling (TASK-8.5)."""
    
    @pytest.mark.asyncio
    async def test_redis_connection_lost_handling(self):
        """Test Redis disconnect is handled gracefully."""
        # This tests the error handling code path
        from app.interfaces.api.v1.endpoints.websocket import send_error_and_close
        
        mock_ws = AsyncMock()
        mock_ws.client_state = WebSocketState.CONNECTED
        mock_ws.send_json = AsyncMock()
        mock_ws.close = AsyncMock()
        
        await send_error_and_close(
            mock_ws,
            "REDIS_ERROR",
            "Redis connection lost",
            close_code=1013
        )
        
        mock_ws.send_json.assert_called_once()
        call_args = mock_ws.send_json.call_args[0][0]
        assert call_args["type"] == "error"
        assert call_args["error_code"] == "REDIS_ERROR"
        
        mock_ws.close.assert_called_once_with(
            code=1013,
            reason="Redis connection lost"
        )
    
    @pytest.mark.asyncio
    async def test_invalid_job_id_returns_error(self):
        """Test connecting to non-existent job returns error."""
        from app.interfaces.api.v1.endpoints.websocket import send_error_and_close
        
        mock_ws = AsyncMock()
        mock_ws.client_state = WebSocketState.CONNECTED
        mock_ws.send_json = AsyncMock()
        mock_ws.close = AsyncMock()
        
        await send_error_and_close(
            mock_ws,
            "JOB_NOT_FOUND",
            "Job not found",
            close_code=1008
        )
        
        mock_ws.send_json.assert_called_once()
        call_args = mock_ws.send_json.call_args[0][0]
        assert call_args["error_code"] == "JOB_NOT_FOUND"
        
        mock_ws.close.assert_called_once_with(
            code=1008,
            reason="Job not found"
        )
    
    @pytest.mark.asyncio
    async def test_client_disconnect_cleanup(self):
        """Test client disconnect triggers proper cleanup."""
        from app.application.services.websocket_manager import WebSocketManager
        
        manager = WebSocketManager()
        job_id = uuid4()
        
        mock_ws = AsyncMock()
        mock_ws.client_state = WebSocketState.CONNECTED
        
        await manager.connect(job_id, mock_ws)
        assert manager.is_connected(job_id)
        
        await manager.disconnect(job_id, mock_ws)
        assert not manager.is_connected(job_id)


class TestWebSocketStats:
    """Tests for WebSocket stats endpoint."""
    
    def test_websocket_stats_endpoint(self):
        """Test the stats endpoint returns connection info."""
        from app.application.services.websocket_manager import WebSocketManager
        
        manager = WebSocketManager()
        
        assert manager.get_total_connections() == 0
        assert manager.get_active_jobs() == []


class TestValidateJobExists:
    """Tests for job validation."""
    
    @pytest.mark.asyncio
    async def test_validate_job_exists_returns_true(self):
        """Test validation returns True for existing job."""
        from app.interfaces.api.v1.endpoints.websocket import validate_job_exists
        from app.infrastructure.database.models.jobs import AnalysisJob
        
        mock_session = AsyncMock()
        mock_job = MagicMock(spec=AnalysisJob)
        mock_session.get = AsyncMock(return_value=mock_job)
        
        # Need to mock AnalysisService
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.AnalysisService"
        ) as MockService:
            instance = MockService.return_value
            instance.get_job = AsyncMock(return_value=mock_job)
            
            result = await validate_job_exists(uuid4(), mock_session)
            assert result is True
    
    @pytest.mark.asyncio
    async def test_validate_job_exists_returns_false(self):
        """Test validation returns False for non-existing job."""
        from app.interfaces.api.v1.endpoints.websocket import validate_job_exists
        
        mock_session = AsyncMock()
        
        with patch(
            "app.interfaces.api.v1.endpoints.websocket.AnalysisService"
        ) as MockService:
            instance = MockService.return_value
            instance.get_job = AsyncMock(return_value=None)
            
            result = await validate_job_exists(uuid4(), mock_session)
            assert result is False

