from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.agent.tool_router import ToolRouter
import app.agent.tool_router as tool_router_mod
from app.core.config import get_settings
from app.infrastructure.database.models.calibration import CalibrationRun
from app.infrastructure.external.physics_client import (
    PhysicsClient as GrpcPhysicsClient,
    LWRBatchResult,
    SumoResult,
)


@dataclass
class _FakeJob:
    input_params: dict[str, Any]


class _FakeSession:
    def __init__(self, job: _FakeJob, calibration: object | None) -> None:
        self._job = job
        self._calibration = calibration
        self.commits = 0

    async def get(self, model: object, key: object):  # noqa: ANN001 - SQLAlchemy-compatible signature
        if model is CalibrationRun:
            return self._calibration
        return self._job

    async def commit(self) -> None:
        self.commits += 1


class _FakeCache:
    pass


class _RecordingSumoPhysicsClient(GrpcPhysicsClient):
    def __init__(self) -> None:  # avoid opening real gRPC channels
        self.sumo_calls: list[dict[str, Any]] = []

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
        self.sumo_calls.append(kwargs)
        scenario = str(kwargs.get("scenario") or "")
        job_id = kwargs.get("job_id")
        return SumoResult(
            job_id=str(job_id),
            scenario=scenario,
            success=True,
            error_message="",
            avg_speed_kph=25.0,
            avg_delay_sec=10.0,
            avg_waiting_time_sec=5.0,
            avg_trip_duration_sec=60.0,
            los_grade="C",
            congestion_index=0.2,
            total_trips=100,
            completed_trips=80,
            metrics_json="{}",
            traffic_side="left",
            design_family_id=None,
            mutation_mode="NONE",
            geometry_mode="osm_radius",
            geometry_fallback_used=False,
            geometry_fallback_reason=None,
        )


@pytest.mark.asyncio
async def test_calibration_vtypes_merge_and_scenario_aliases_normalize(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_estimate_vehicle_mix(*args: Any, **kwargs: Any):  # noqa: ANN401
        return None, None

    monkeypatch.setattr(tool_router_mod, "_estimate_vehicle_mix", _fake_estimate_vehicle_mix)
    monkeypatch.setenv("ENGINE_STRICT_MODE", "false")
    monkeypatch.setenv("SUMO_ENABLED", "true")
    get_settings.cache_clear()

    job_id = uuid4()
    calibration_id = uuid4()

    job = _FakeJob(
        input_params={
            "lat": 12.97,
            "lon": 77.59,
            "radius_m": 1200,
            "calibration_id": str(calibration_id),
            "sumo_tuning": {
                "enabled": True,
                "use_defaults": True,
                "scenarios": [
                    # Legacy keys must be accepted and apply to canonical scenarios.
                    {"scenario": "max_throughput", "vtypes": {"bus": {"sigma": 0.9}}},
                    {"scenario": "max_safety", "vtypes": {"passenger": {"sigma": 0.8}}},
                ],
            },
        }
    )

    calibration = SimpleNamespace(
        id=calibration_id,
        status="completed",
        calibrated_vtype_params={
            "vtypes": {
                "passenger": {"sigma": 0.5, "minGap": 1.2},
            }
        },
    )

    session = _FakeSession(job=job, calibration=calibration)
    client = _RecordingSumoPhysicsClient()
    router = ToolRouter(session=session, cache=_FakeCache(), physics_client=client)

    result = await router.execute("calculate_lwr_shockwaves", {"job_id": str(job_id)})
    assert result.success is True

    # Ensure we actually ran canonical SUMO scenarios.
    scenarios_called = {str(call.get("scenario")) for call in client.sumo_calls}
    assert {"baseline", "safety", "throughput", "balanced"}.issubset(scenarios_called)
    assert "max_throughput" not in scenarios_called
    assert "max_safety" not in scenarios_called

    # For throughput: calibration + user vtypes should merge (bus from user, passenger from calibration).
    throughput_call = next(c for c in client.sumo_calls if c.get("scenario") == "throughput")
    throughput_vtypes = (throughput_call.get("scenario_tuning") or {}).get("vtypes") or {}
    assert set(throughput_vtypes.keys()) == {"passenger", "bus"}
    assert throughput_vtypes["bus"] == {"sigma": 0.9}
    assert throughput_vtypes["passenger"] == {"sigma": 0.5, "minGap": 1.2}

    # For safety: user-provided vtypes override calibration (per-vtype map overwrite semantics).
    safety_call = next(c for c in client.sumo_calls if c.get("scenario") == "safety")
    safety_vtypes = (safety_call.get("scenario_tuning") or {}).get("vtypes") or {}
    assert safety_vtypes.get("passenger") == {"sigma": 0.8}

    # Persisted payload must use canonical keys going forward (while accepting legacy on input).
    persisted = job.input_params.get("sumo_scenarios")
    assert isinstance(persisted, dict)
    runs = persisted.get("runs") or []
    run_keys = {r.get("scenario") for r in runs if isinstance(r, dict)}
    assert {"baseline", "safety", "throughput", "balanced"}.issubset(run_keys)
    assert "max_throughput" not in run_keys
    assert "max_safety" not in run_keys

    persisted_tuning = (persisted.get("config") or {}).get("sumo_tuning") or {}
    scenarios = persisted_tuning.get("scenarios") or []
    assert any(s.get("scenario") == "throughput" for s in scenarios if isinstance(s, dict))
    assert any(s.get("scenario") == "safety" for s in scenarios if isinstance(s, dict))

