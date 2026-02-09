from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import uuid4, UUID

import pytest

from app.agent.tool_router import ToolRouter
import app.agent.tool_router as tool_router_mod
from app.core.config import get_settings
from app.infrastructure.external.physics_client import (
    PhysicsClient as GrpcPhysicsClient,
    LWRBatchResult,
    SumoResult,
)


@dataclass
class _FakeJob:
    input_params: dict[str, Any]


class _FakeSession:
    def __init__(self, job: _FakeJob):
        self._job = job
        self.commits = 0

    async def get(self, model: object, job_id: object):  # noqa: ANN001 - signature matches SQLAlchemy usage
        return self._job

    async def commit(self) -> None:
        self.commits += 1


class _FakeCache:
    pass


class _FailingSumoPhysicsClient(GrpcPhysicsClient):
    def __init__(self) -> None:  # avoid opening real gRPC channels
        pass

    async def calculate_lwr_batch(self, job_id: UUID, timeout: float = 60.0) -> LWRBatchResult:
        return LWRBatchResult(
            job_id=str(job_id),
            total_links_analyzed=0,
            critical_link_ids=[],
            execution_time_ms=1,
            results=[],
            error_message=None,
        )

    async def run_sumo_simulation(self, *args: Any, **kwargs: Any) -> SumoResult:  # noqa: ANN401
        scenario = kwargs.get("scenario") or ""
        job_id = kwargs.get("job_id")
        return SumoResult(
            job_id=str(job_id),
            scenario=str(scenario),
            success=False,
            error_message="forced SUMO failure",
            avg_speed_kph=0.0,
            avg_delay_sec=0.0,
            avg_waiting_time_sec=0.0,
            avg_trip_duration_sec=0.0,
            los_grade="N/A",
            congestion_index=0.0,
            total_trips=0,
            completed_trips=0,
            metrics_json="{}",
        )


class _ExceptionSumoPhysicsClient(_FailingSumoPhysicsClient):
    async def run_sumo_simulation(self, *args: Any, **kwargs: Any) -> SumoResult:  # noqa: ANN401
        raise RuntimeError("SUMO crashed")


@pytest.mark.asyncio
async def test_strict_mode_fails_job_when_sumo_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_estimate_vehicle_mix(*args: Any, **kwargs: Any):  # noqa: ANN401
        return None, None

    monkeypatch.setattr(tool_router_mod, "_estimate_vehicle_mix", _fake_estimate_vehicle_mix)
    monkeypatch.setenv("ENGINE_STRICT_MODE", "true")
    monkeypatch.setenv("SUMO_ENABLED", "true")
    get_settings.cache_clear()

    job_id = uuid4()
    job = _FakeJob(input_params={"lat": 12.97, "lon": 77.59, "radius_m": 1200})
    session = _FakeSession(job)
    router = ToolRouter(session=session, cache=_FakeCache(), physics_client=_FailingSumoPhysicsClient())

    result = await router.execute("calculate_lwr_shockwaves", {"job_id": str(job_id)})
    assert result.success is False
    assert "SUMO scenario" in (result.error or "")


@pytest.mark.asyncio
async def test_non_strict_mode_persists_skipped_payload_on_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_estimate_vehicle_mix(*args: Any, **kwargs: Any):  # noqa: ANN401
        return None, None

    monkeypatch.setattr(tool_router_mod, "_estimate_vehicle_mix", _fake_estimate_vehicle_mix)
    monkeypatch.setenv("ENGINE_STRICT_MODE", "false")
    monkeypatch.setenv("SUMO_ENABLED", "true")
    get_settings.cache_clear()

    job_id = uuid4()
    job = _FakeJob(input_params={"lat": 12.97, "lon": 77.59, "radius_m": 1200})
    session = _FakeSession(job)
    router = ToolRouter(session=session, cache=_FakeCache(), physics_client=_ExceptionSumoPhysicsClient())

    result = await router.execute("calculate_lwr_shockwaves", {"job_id": str(job_id)})
    assert result.success is True

    assert isinstance(job.input_params.get("sumo_scenarios"), dict)
    assert job.input_params["sumo_scenarios"].get("skipped") is True
    assert isinstance(job.input_params.get("sumo_metrics"), dict)
    assert job.input_params["sumo_metrics"].get("skipped") is True
