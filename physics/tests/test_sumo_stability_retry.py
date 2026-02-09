from __future__ import annotations

from app.sumo_service import run_with_sublane_stability_retry
from app.sumo.simulation_runner import SimulationConfig, SimulationResult


def _fail_result(msg: str) -> SimulationResult:
    return SimulationResult(
        success=False,
        simulation_time_sec=0.0,
        steps_completed=0,
        vehicles_departed=0,
        vehicles_arrived=0,
        error_message=msg,
        log_tail=msg,
    )


def _ok_result() -> SimulationResult:
    return SimulationResult(
        success=True,
        simulation_time_sec=10.0,
        steps_completed=100,
        vehicles_departed=10,
        vehicles_arrived=9,
        error_message=None,
        log_tail=None,
    )


def test_stability_retry_disables_lateral_resolution_on_known_assertion() -> None:
    seen = []

    def run_once(cfg: SimulationConfig) -> SimulationResult:
        seen.append(cfg.lateral_resolution)
        if len(seen) == 1:
            return _fail_result("MSCFModel.cpp:818 Assertion failed: something")
        return _ok_result()

    sim_cfg = SimulationConfig(end_time=60.0, lateral_resolution=0.8)
    result, retry_used, retry_reason = run_with_sublane_stability_retry(run_once=run_once, sim_config=sim_cfg)

    assert retry_used is True
    assert "MSCFModel.cpp" in retry_reason
    assert seen == [0.8, None]
    assert getattr(result, "success", False) is True


def test_stability_retry_not_used_for_non_matching_failure() -> None:
    seen = []

    def run_once(cfg: SimulationConfig) -> SimulationResult:
        seen.append(cfg.lateral_resolution)
        return _fail_result("Some other error without the assertion signature")

    sim_cfg = SimulationConfig(end_time=60.0, lateral_resolution=0.8)
    result, retry_used, _retry_reason = run_with_sublane_stability_retry(run_once=run_once, sim_config=sim_cfg)

    assert retry_used is False
    assert seen == [0.8]
    assert getattr(result, "success", True) is False

