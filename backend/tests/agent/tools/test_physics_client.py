"""
Tests for gRPC Physics Client.

TASK-5.7 validation tests.
"""

import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent.tools.physics_client import (
    PhysicsClient,
    LWRResult,
    LWRBatchResult,
    ParadoxResult,
    get_physics_client,
    close_physics_client,
)


class TestLWRResult:
    """Test LWRResult dataclass."""
    
    def test_result_creation(self):
        """Test creating LWR result."""
        result = LWRResult(
            link_id=42,
            wave_speed=-18.5,
            density_critical=45.0,
            queue_length_m=150.0,
            cascade_time_min=8.5,
            is_critical=True,
        )
        
        assert result.link_id == 42
        assert result.wave_speed == -18.5
        assert result.is_critical is True


class TestLWRBatchResult:
    """Test LWRBatchResult dataclass."""
    
    def test_batch_result(self):
        """Test creating batch result."""
        result = LWRBatchResult(
            job_id="test-job-id",
            total_links_analyzed=50,
            critical_link_ids=[1, 5, 12],
            results=[],
            execution_time_ms=3000,
        )
        
        assert result.total_links_analyzed == 50
        assert len(result.critical_link_ids) == 3
        assert result.error_message is None
    
    def test_batch_result_with_error(self):
        """Test batch result with error."""
        result = LWRBatchResult(
            job_id="test-job-id",
            total_links_analyzed=0,
            critical_link_ids=[],
            results=[],
            execution_time_ms=0,
            error_message="gRPC timeout",
        )
        
        assert result.error_message == "gRPC timeout"


class TestParadoxResult:
    """Test ParadoxResult dataclass."""
    
    def test_paradox_result(self):
        """Test creating paradox result."""
        result = ParadoxResult(
            job_id="test-job-id",
            improvement_link_id=7,
            baseline_system_cost=1000.0,
            improved_system_cost=1100.0,
            system_cost_delta_pct=10.0,
            paradox_risk=0.8,
            recommendation="ABORT",
            iterations=45,
            execution_time_ms=60000,
        )
        
        assert result.paradox_risk == 0.8
        assert result.recommendation == "ABORT"
        assert result.error_message is None


class TestPhysicsClient:
    """Test PhysicsClient class."""
    
    def test_client_creation(self):
        """Test client can be created."""
        client = PhysicsClient(address="localhost:50051")
        
        assert client is not None
        assert client.address == "localhost:50051"
    
    def test_client_default_url(self):
        """Test client uses default URL from settings."""
        with patch("app.infrastructure.external.physics_client.get_settings") as mock_settings:
            mock_settings.return_value.physics_grpc_url = "physics:50051"
            
            client = PhysicsClient()
            
            assert client.address == "physics:50051"
    
    @pytest.mark.asyncio
    async def test_connect_creates_channel(self):
        """Test connect creates gRPC channel."""
        with patch("app.infrastructure.external.physics_client.grpc.aio.insecure_channel") as mock_channel:
            mock_channel.return_value = MagicMock()
            
            client = PhysicsClient(address="localhost:50051")
            await client._ensure_connected()
            
            mock_channel.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_close_cleans_up_channel(self):
        """Test close cleans up gRPC channel."""
        mock_channel = AsyncMock()
        
        client = PhysicsClient(address="localhost:50051")
        client.channel = mock_channel
        
        await client.close()
        
        mock_channel.close.assert_called_once()
        assert client.channel is None
    
    @pytest.mark.asyncio
    async def test_calculate_lwr_batch_success(self):
        """Test successful LWR batch calculation."""
        mock_channel = AsyncMock()
        mock_stub = AsyncMock()
        
        # Mock response
        mock_response = MagicMock()
        mock_response.job_id = "test-job"
        mock_response.total_links_analyzed = 50
        mock_response.critical_link_ids = [1, 5, 12]
        mock_response.execution_time_ms = 3000
        mock_response.error_message = ""
        mock_response.results = []
        
        mock_stub.CalculateShockwaveBatch = AsyncMock(return_value=mock_response)

        with patch("app.infrastructure.external.physics_client.grpc.aio.insecure_channel") as mock_grpc:
            mock_grpc.return_value = mock_channel

            with patch("app.generated.physics_pb2") as mock_pb2:
                mock_pb2.JobRequest = MagicMock

                client = PhysicsClient(address="localhost:50051")
                client.lwr_stub = mock_stub
                client.channel = mock_channel
                client._connected = True

                result = await client.calculate_lwr_batch(
                    job_id=uuid.uuid4(),
                    timeout=60.0,
                )

                assert result.total_links_analyzed == 50
                assert len(result.critical_link_ids) == 3
    
    @pytest.mark.asyncio
    async def test_calculate_lwr_batch_grpc_error(self):
        """Test LWR batch calculation with gRPC error."""
        import grpc
        
        mock_channel = AsyncMock()
        mock_stub = AsyncMock()
        mock_stub.CalculateShockwaveBatch = AsyncMock(
            side_effect=grpc.RpcError("Connection refused")
        )
        
        client = PhysicsClient(address="localhost:50051")
        client.lwr_stub = mock_stub
        client.channel = mock_channel
        client._connected = True
        
        with patch("app.generated.physics_pb2") as mock_pb2:
            mock_pb2.JobRequest = MagicMock
            
            result = await client.calculate_lwr_batch(
                job_id=uuid.uuid4(),
                timeout=60.0,
            )
            
            assert result.total_links_analyzed == 0
            assert result.error_message != ""
    
    @pytest.mark.asyncio
    async def test_detect_paradox_success(self):
        """Test successful paradox detection."""
        mock_channel = AsyncMock()
        mock_stub = AsyncMock()
        
        # Mock response
        mock_response = MagicMock()
        mock_response.job_id = "test-job"
        mock_response.improvement_link_id = 7
        mock_response.baseline_system_cost = 1000.0
        mock_response.improved_system_cost = 1100.0
        mock_response.system_cost_delta_pct = 10.0
        mock_response.paradox_risk = 0.8
        mock_response.recommendation = "ABORT"
        mock_response.iterations = 45
        mock_response.execution_time_ms = 60000
        mock_response.error_message = ""
        
        mock_stub.DetectParadox = AsyncMock(return_value=mock_response)
        
        client = PhysicsClient(address="localhost:50051")
        client.braess_stub = mock_stub
        client.channel = mock_channel
        client._connected = True
        
        with patch("app.generated.physics_pb2") as mock_pb2:
            mock_pb2.ParadoxRequest = MagicMock
            
            result = await client.detect_paradox(
                job_id=uuid.uuid4(),
                improvement_link_id=7,
                capacity_increase=1.5,
                timeout=90.0,
            )
            
            assert result.paradox_risk == 0.8
            assert result.recommendation == "ABORT"
    
    @pytest.mark.asyncio
    async def test_detect_paradox_grpc_error(self):
        """Test paradox detection with gRPC error."""
        import grpc
        
        mock_channel = AsyncMock()
        mock_stub = AsyncMock()
        mock_stub.DetectParadox = AsyncMock(
            side_effect=grpc.RpcError("Timeout")
        )
        
        client = PhysicsClient(address="localhost:50051")
        client.braess_stub = mock_stub
        client.channel = mock_channel
        client._connected = True
        
        with patch("app.generated.physics_pb2") as mock_pb2:
            mock_pb2.ParadoxRequest = MagicMock
            
            result = await client.detect_paradox(
                job_id=uuid.uuid4(),
                improvement_link_id=7,
                capacity_increase=1.5,
            )
            
            assert result.error_message is not None
            assert result.error_message != ""


class TestPhysicsClientSingleton:
    """Test physics client singleton functions."""
    
    def test_get_physics_client_returns_singleton(self):
        """Test get_physics_client returns a singleton."""
        import app.infrastructure.external.physics_client as module
        
        # Reset singleton
        module._client = None
        
        client1 = get_physics_client()
        client2 = get_physics_client()
        
        assert client1 is client2
    
    @pytest.mark.asyncio
    async def test_close_physics_client(self):
        """Test close_physics_client cleans up."""
        import app.infrastructure.external.physics_client as module
        
        # Set up mock client
        mock_client = AsyncMock()
        module._client = mock_client
        
        await close_physics_client()
        
        mock_client.close.assert_called_once()
        assert module._client is None
