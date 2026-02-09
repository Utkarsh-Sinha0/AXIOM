"""
Test for Sprint 5-T1: WebSocket endpoint with connection handling.
"""

import asyncio
import json
import pytest
from uuid import uuid4
from fastapi.testclient import TestClient
from httpx import AsyncClient

from app.main import app


class TestWebSocketEndpoint:
    """Test WebSocket endpoint connection handling."""

    @pytest.mark.asyncio
    async def test_websocket_connection_accept(self):
        """Test that WebSocket accepts connections."""
        client = TestClient(app)
        
        with client.websocket_connect(f"/api/v1/ws/{uuid4()}") as websocket:
            # Should connect without immediate error
            assert websocket is not None
            
            # Should receive some message (likely an error since job doesn't exist)
            data = websocket.receive_json()
            assert "type" in data
            assert "job_id" in data

    @pytest.mark.asyncio 
    async def test_websocket_invalid_job_id(self):
        """Test WebSocket with invalid job ID format."""
        client = TestClient(app)
        
        with pytest.raises(Exception):
            with client.websocket_connect("/api/v1/ws/invalid-uuid"):
                pass

    @pytest.mark.asyncio
    async def test_websocket_stats_endpoint(self):
        """Test WebSocket stats endpoint."""
        from httpx import ASGITransport
        
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/ws/stats")
            assert response.status_code == 200
            
            data = response.json()
            assert "total_connections" in data
            assert "active_jobs" in data
            assert "timestamp" in data
            assert isinstance(data["total_connections"], int)
            assert isinstance(data["active_jobs"], (dict, list))  # Can be either format


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
