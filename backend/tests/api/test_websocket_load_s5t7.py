"""
Test for Sprint 5-T7: WebSocket load testing framework validation.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from tests.load.websocket_load_test_s5t7 import WebSocketLoadTester


class TestWebSocketLoadTesting:
    """Test WebSocket load testing framework."""

    @pytest.mark.asyncio
    async def test_single_connection_test_success(self):
        """Test single connection test with successful connection."""
        tester = WebSocketLoadTester()
        job_id = str(uuid4())
        
        # Mock websockets.connect
        with patch('tests.load.websocket_load_test_s5t7.websockets.connect') as mock_connect:
            mock_websocket = AsyncMock()
            mock_connect.return_value.__aenter__.return_value = mock_websocket
            
            # Mock receiving messages
            mock_websocket.recv.side_effect = [
                '{"type": "connected", "job_id": "' + job_id + '"}',
                '{"type": "progress", "progress": 50}',
                asyncio.TimeoutError()  # End test
            ]
            
            result = await tester.single_connection_test(job_id, duration=1)
            
            assert result["success"] is True
            assert result["job_id"] == job_id
            assert result["messages_received"] == 2
            assert result["messages_per_second"] >= 2.0
            assert result["connection_time"] is not None

    @pytest.mark.asyncio
    async def test_single_connection_test_failure(self):
        """Test single connection test with connection failure."""
        tester = WebSocketLoadTester()
        job_id = str(uuid4())
        
        # Mock websockets.connect to raise exception
        with patch('tests.load.websocket_load_test_s5t7.websockets.connect') as mock_connect:
            mock_connect.side_effect = Exception("Connection failed")
            
            result = await tester.single_connection_test(job_id, duration=1)
            
            assert result["success"] is False
            assert result["error"] == "Connection failed"
            assert result["messages_received"] == 0
            assert result["messages_per_second"] == 0

    @pytest.mark.asyncio
    async def test_concurrent_connections_test(self):
        """Test concurrent connections test."""
        tester = WebSocketLoadTester()
        
        # Mock single_connection_test to return predictable results
        async def mock_single_test(job_id, duration):
            await asyncio.sleep(0.1)  # Simulate some work
            return {
                "job_id": job_id,
                "success": True,
                "connection_time": 0.05,
                "total_time": 0.1,
                "messages_received": 5,
                "messages_per_second": 50.0
            }
        
        with patch.object(tester, 'single_connection_test', side_effect=mock_single_test):
            result = await tester.concurrent_connections_test(num_connections=5, duration=1)
            
            assert result["total_connections"] == 5
            assert result["successful_connections"] == 5
            assert result["failed_connections"] == 0
            assert result["success_rate"] == 100.0
            assert result["avg_connection_time"] == 0.05
            assert result["total_messages_received"] == 25  # 5 connections * 5 messages

    @pytest.mark.asyncio
    async def test_ramp_up_test(self):
        """Test ramp-up test functionality."""
        tester = WebSocketLoadTester()
        
        # Mock single_connection_test
        async def mock_single_test(job_id, duration):
            await asyncio.sleep(0.05)  # Simulate work
            return {
                "job_id": job_id,
                "success": True,
                "connection_time": 0.02,
                "total_time": 0.05,
                "messages_received": 2,
                "messages_per_second": 40.0
            }
        
        with patch.object(tester, 'single_connection_test', side_effect=mock_single_test):
            result = await tester.ramp_up_test(
                max_connections=3, 
                ramp_duration=1, 
                test_duration=1
            )
            
            assert result["max_connections"] == 3
            assert result["successful_connections"] == 3
            assert result["success_rate"] == 100.0
            assert result["total_messages_received"] == 6  # 3 connections * 2 messages


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
