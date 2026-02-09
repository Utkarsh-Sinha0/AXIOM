"""
Unit Tests for Physics gRPC Client
Sprint 6: Testing & Quality Assurance

Updated to match the V3 physics client (LWR, Braess, SUMO).
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
import grpc

from app.infrastructure.external.physics_client import PhysicsClient
from app.generated import physics_pb2


class TestPhysicsClient:
    """Test PhysicsClient gRPC communication."""

    @pytest.fixture
    def physics_client(self):
        """Create PhysicsClient instance."""
        return PhysicsClient("localhost:50051")

    @pytest.mark.asyncio
    async def test_calculate_lwr_batch_success(self, physics_client):
        job_id = uuid4()

        response = physics_pb2.LWRBatchResponse(
            job_id=str(job_id),
            total_links_analyzed=1,
            critical_link_ids=[1],
            execution_time_ms=12,
            error_message="",
        )
        response.results.append(
            physics_pb2.LinkResult(
                link_id=1,
                wave_speed=-20.5,
                density_critical=42.0,
                queue_length_m=120.0,
                cascade_time_min=4.2,
                is_critical=True,
            )
        )

        physics_client.lwr_stub = MagicMock()
        physics_client.lwr_stub.CalculateShockwaveBatch = AsyncMock(return_value=response)
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.calculate_lwr_batch(job_id)

        assert result.total_links_analyzed == 1
        assert result.critical_link_ids == [1]
        assert result.results[0].link_id == 1
        assert result.results[0].is_critical is True

    @pytest.mark.asyncio
    async def test_calculate_lwr_batch_unavailable(self, physics_client):
        with patch.object(physics_client, "_ensure_connected", AsyncMock(return_value=False)):
            result = await physics_client.calculate_lwr_batch(uuid4())
            assert result.error_message == "Physics engine unavailable"

    @pytest.mark.asyncio
    async def test_detect_paradox_success(self, physics_client):
        job_id = uuid4()
        response = physics_pb2.ParadoxResponse(
            job_id=str(job_id),
            improvement_link_id=5,
            baseline_system_cost=100.0,
            improved_system_cost=112.0,
            system_cost_delta_pct=12.0,
            paradox_risk=0.6,
            recommendation="CAUTION",
            iterations=8,
            execution_time_ms=45,
            error_message="",
        )

        physics_client.braess_stub = MagicMock()
        physics_client.braess_stub.DetectParadox = AsyncMock(return_value=response)
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.detect_paradox(job_id, improvement_link_id=5, capacity_increase=1.5)
        assert result.paradox_risk == 0.6
        assert result.recommendation == "CAUTION"

    @pytest.mark.asyncio
    async def test_detect_paradox_grpc_error(self, physics_client):
        physics_client.braess_stub = MagicMock()
        physics_client.braess_stub.DetectParadox = AsyncMock(side_effect=grpc.RpcError("gRPC error"))
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.detect_paradox(uuid4(), improvement_link_id=1, capacity_increase=1.5)
        assert result.error_message is not None

    @pytest.mark.asyncio
    async def test_run_sumo_simulation_success(self, physics_client):
        job_id = uuid4()
        response = physics_pb2.SumoSimulationResponse(
            job_id=str(job_id),
            success=True,
            error_message="",
            avg_speed_kph=28.5,
            avg_delay_sec=42.0,
            avg_waiting_time_sec=18.0,
            avg_trip_duration_sec=240.0,
            los_grade="C",
            congestion_index=0.35,
            total_trips=120,
            completed_trips=118,
            metrics_json="{}",
        )

        physics_client.sumo_stub = MagicMock()
        physics_client.sumo_stub.RunSimulation = AsyncMock(return_value=response)
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.run_sumo_simulation(
            job_id=job_id,
            lat=12.97,
            lon=77.59,
            radius_m=1200,
            duration_sec=3600,
            total_vehicles=1200,
        )
        assert result.success is True
        assert result.avg_speed_kph == 28.5

    @pytest.mark.asyncio
    async def test_run_sumo_simulation_grpc_error(self, physics_client):
        physics_client.sumo_stub = MagicMock()
        physics_client.sumo_stub.RunSimulation = AsyncMock(side_effect=grpc.RpcError("deadline"))
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.run_sumo_simulation(
            job_id=uuid4(),
            lat=12.97,
            lon=77.59,
            radius_m=1200,
            duration_sec=3600,
            total_vehicles=1200,
        )
        assert result.success is False
        assert result.error_message is not None

    @pytest.mark.asyncio
    async def test_check_health_serving(self, physics_client):
        response = physics_pb2.HealthCheckResponse(
            status=physics_pb2.HealthCheckResponse.SERVING
        )

        physics_client.health_stub = MagicMock()
        physics_client.health_stub.Check = AsyncMock(return_value=response)
        physics_client._connected = True
        physics_client.channel = MagicMock()

        result = await physics_client.check_health(service="sumo")
        assert result["ok"] is True
        assert result["status"] == "SERVING"

    @pytest.mark.asyncio
    async def test_check_health_unavailable(self, physics_client):
        with patch.object(physics_client, "_ensure_connected", AsyncMock(return_value=False)):
            result = await physics_client.check_health(service="sumo")
            assert result["ok"] is False
            assert result["status"] == "UNAVAILABLE"

    def test_client_configuration(self, physics_client):
        assert physics_client.address == "localhost:50051"
        assert physics_client.channel is None
        assert physics_client.lwr_stub is None
