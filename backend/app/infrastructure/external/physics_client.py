"""
AXIOM Urban V3.0 - Physics gRPC Client

Client for LWR, Braess, and SUMO services exposed by the physics engine.
Falls back to safe mock outputs if gRPC is unavailable.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Optional, List
from uuid import UUID

import grpc

from app.core.config import get_settings
from app.generated import physics_pb2, physics_pb2_grpc

logger = logging.getLogger(__name__)

# Version metadata sent with every gRPC call for forward compatibility.
# If the physics server evolves its proto, both sides can detect mismatches.
_GRPC_METADATA = (("x-axiom-proto-version", "1.0"),)


@dataclass
class LWRResult:
    link_id: int
    wave_speed: float
    is_critical: bool
    queue_length_m: float
    density_critical: float = 0.0
    cascade_time_min: float = 0.0


@dataclass
class LWRBatchResult:
    job_id: str
    total_links_analyzed: int
    critical_link_ids: List[int]
    execution_time_ms: int
    results: List[LWRResult] = field(default_factory=list)
    error_message: Optional[str] = None


@dataclass
class ParadoxResult:
    job_id: str
    improvement_link_id: int
    baseline_system_cost: float
    improved_system_cost: float
    system_cost_delta_pct: float
    paradox_risk: float
    recommendation: str
    iterations: int
    execution_time_ms: int
    error_message: Optional[str] = None


@dataclass
class SumoResult:
    job_id: str
    scenario: str
    success: bool
    error_message: Optional[str]
    avg_speed_kph: float
    avg_delay_sec: float
    avg_waiting_time_sec: float
    avg_trip_duration_sec: float
    los_grade: str
    congestion_index: float
    total_trips: int
    completed_trips: int
    metrics_json: str
    traffic_side: Optional[str] = None
    design_family_id: Optional[str] = None
    mutation_mode: Optional[str] = None
    geometry_mode: Optional[str] = None
    geometry_fallback_used: bool = False
    geometry_fallback_reason: Optional[str] = None


class PhysicsClient:
    """gRPC client for physics engine services."""

    def __init__(self, address: Optional[str] = None):
        settings = get_settings()
        self.address = address or settings.physics_grpc_url
        self.channel: Optional[grpc.aio.Channel] = None
        self.lwr_stub: Optional[physics_pb2_grpc.LWRServiceStub] = None
        self.braess_stub: Optional[physics_pb2_grpc.BraessServiceStub] = None
        self.health_stub: Optional[physics_pb2_grpc.HealthStub] = None
        self.sumo_stub: Optional[physics_pb2_grpc.SumoServiceStub] = None
        self._connected = False

    async def _ensure_connected(self) -> bool:
        if self._connected and self.channel:
            return True
        try:
            self.channel = grpc.aio.insecure_channel(self.address)
            # Try a short connection readiness check
            try:
                await asyncio.wait_for(self.channel.channel_ready(), timeout=2.0)
            except Exception:
                # Continue; calls will fail if not ready
                pass
            self.lwr_stub = physics_pb2_grpc.LWRServiceStub(self.channel)
            self.braess_stub = physics_pb2_grpc.BraessServiceStub(self.channel)
            self.health_stub = physics_pb2_grpc.HealthStub(self.channel)
            self.sumo_stub = physics_pb2_grpc.SumoServiceStub(self.channel)
            self._connected = True
            return True
        except Exception as exc:
            logger.warning(f"Physics gRPC connection failed: {exc}")
            self._connected = False
            return False

    async def close(self) -> None:
        if self.channel:
            await self.channel.close()
        self.channel = None
        self._connected = False
        self.health_stub = None

    async def check_health(self, service: str = "", timeout: float = 2.0) -> dict[str, object]:
        """
        Query the physics engine gRPC Health service.

        Returns:
            Dict with keys:
              - ok: bool
              - status: str (UNKNOWN|SERVING|NOT_SERVING|UNAVAILABLE)
              - error: optional str
        """
        if not await self._ensure_connected() or not self.health_stub:
            return {"ok": False, "status": "UNAVAILABLE", "error": "Physics engine unavailable"}

        try:
            req = physics_pb2.HealthCheckRequest(service=str(service or ""))
            resp = await self.health_stub.Check(req, timeout=timeout, metadata=_GRPC_METADATA)
            status_map = {
                physics_pb2.HealthCheckResponse.UNKNOWN: "UNKNOWN",
                physics_pb2.HealthCheckResponse.SERVING: "SERVING",
                physics_pb2.HealthCheckResponse.NOT_SERVING: "NOT_SERVING",
            }
            status_str = status_map.get(getattr(resp, "status", 0), str(getattr(resp, "status", 0)))
            return {
                "ok": getattr(resp, "status", 0) == physics_pb2.HealthCheckResponse.SERVING,
                "status": status_str,
            }
        except grpc.RpcError as exc:
            return {"ok": False, "status": "UNAVAILABLE", "error": str(exc)}

    async def calculate_lwr_batch(self, job_id: UUID, timeout: float = 60.0) -> LWRBatchResult:
        from app.infrastructure.external.circuit_breaker import (
            physics_breaker,
            CircuitBreakerError,
        )

        try:
            async with physics_breaker:
                return await self._calculate_lwr_batch_inner(job_id, timeout)
        except CircuitBreakerError:
            return LWRBatchResult(
                job_id=str(job_id),
                total_links_analyzed=0,
                critical_link_ids=[],
                execution_time_ms=0,
                results=[],
                error_message="Physics circuit breaker open - too many recent failures",
            )

    async def _calculate_lwr_batch_inner(self, job_id: UUID, timeout: float) -> LWRBatchResult:
        if not await self._ensure_connected() or not self.lwr_stub:
            return LWRBatchResult(
                job_id=str(job_id),
                total_links_analyzed=0,
                critical_link_ids=[],
                execution_time_ms=0,
                results=[],
                error_message="Physics engine unavailable",
            )

        try:
            request = physics_pb2.JobRequest(job_id=str(job_id))
            response = await self.lwr_stub.CalculateShockwaveBatch(
                request, timeout=timeout, metadata=_GRPC_METADATA,
            )
            results = [
                LWRResult(
                    link_id=r.link_id,
                    wave_speed=r.wave_speed,
                    is_critical=r.is_critical,
                    queue_length_m=r.queue_length_m,
                    density_critical=r.density_critical,
                    cascade_time_min=r.cascade_time_min,
                )
                for r in response.results
            ]
            return LWRBatchResult(
                job_id=response.job_id,
                total_links_analyzed=response.total_links_analyzed,
                critical_link_ids=list(response.critical_link_ids),
                execution_time_ms=response.execution_time_ms,
                results=results,
                error_message=response.error_message or None,
            )
        except grpc.RpcError as exc:
            return LWRBatchResult(
                job_id=str(job_id),
                total_links_analyzed=0,
                critical_link_ids=[],
                execution_time_ms=0,
                results=[],
                error_message=str(exc),
            )

    async def detect_paradox(
        self,
        job_id: UUID,
        improvement_link_id: int,
        capacity_increase: float,
        timeout: float = 90.0,
    ) -> ParadoxResult:
        from app.infrastructure.external.circuit_breaker import (
            physics_breaker,
            CircuitBreakerError,
        )

        try:
            async with physics_breaker:
                return await self._detect_paradox_inner(
                    job_id, improvement_link_id, capacity_increase, timeout
                )
        except CircuitBreakerError:
            return ParadoxResult(
                job_id=str(job_id),
                improvement_link_id=improvement_link_id,
                baseline_system_cost=0.0,
                improved_system_cost=0.0,
                system_cost_delta_pct=0.0,
                paradox_risk=0.0,
                recommendation="Physics circuit breaker open",
                iterations=0,
                execution_time_ms=0,
                error_message="Physics circuit breaker open - too many recent failures",
            )

    async def _detect_paradox_inner(
        self,
        job_id: UUID,
        improvement_link_id: int,
        capacity_increase: float,
        timeout: float,
    ) -> ParadoxResult:
        if not await self._ensure_connected() or not self.braess_stub:
            return ParadoxResult(
                job_id=str(job_id),
                improvement_link_id=improvement_link_id,
                baseline_system_cost=0.0,
                improved_system_cost=0.0,
                system_cost_delta_pct=0.0,
                paradox_risk=0.0,
                recommendation="Physics engine unavailable",
                iterations=0,
                execution_time_ms=0,
                error_message="Physics engine unavailable",
            )

        try:
            request = physics_pb2.ParadoxRequest(
                job_id=str(job_id),
                improvement_link_id=improvement_link_id,
                capacity_increase=capacity_increase,
            )
            response = await self.braess_stub.DetectParadox(
                request, timeout=timeout, metadata=_GRPC_METADATA,
            )
            return ParadoxResult(
                job_id=response.job_id,
                improvement_link_id=response.improvement_link_id,
                baseline_system_cost=response.baseline_system_cost,
                improved_system_cost=response.improved_system_cost,
                system_cost_delta_pct=response.system_cost_delta_pct,
                paradox_risk=response.paradox_risk,
                recommendation=response.recommendation,
                iterations=response.iterations,
                execution_time_ms=response.execution_time_ms,
                error_message=response.error_message or None,
            )
        except grpc.RpcError as exc:
            return ParadoxResult(
                job_id=str(job_id),
                improvement_link_id=improvement_link_id,
                baseline_system_cost=0.0,
                improved_system_cost=0.0,
                system_cost_delta_pct=0.0,
                paradox_risk=0.0,
                recommendation="Physics engine unavailable",
                iterations=0,
                execution_time_ms=0,
                error_message=str(exc),
            )

    async def run_sumo_simulation(
        self,
        job_id: UUID,
        lat: float,
        lon: float,
        radius_m: int,
        duration_sec: int,
        total_vehicles: int,
        random_seed: int = 42,
        scenario: str | None = None,
        vehicle_mix: dict[str, float] | None = None,
        scenario_tuning: dict[str, object] | None = None,
        traffic_side: str | None = None,  # "left" | "right" | None
        design_family_id: str | None = None,
        mutation_mode: str | None = None,  # "NONE" | "SUMO_MUTABLE" | "PARAMETRIC_APPROX" | "SVG_ONLY" | None
        geometry_geojson: dict | None = None,
        geometry_mode: str | None = None,  # "geojson_exact" | "osm_radius" | None
        timeout: float = 300.0,
    ) -> SumoResult:
        from app.infrastructure.external.circuit_breaker import (
            physics_breaker,
            CircuitBreakerError,
        )

        try:
            async with physics_breaker:
                return await self._run_sumo_simulation_inner(
                    job_id, lat, lon, radius_m, duration_sec,
                    total_vehicles, random_seed, scenario,
                    vehicle_mix, scenario_tuning, traffic_side, design_family_id, mutation_mode,
                    geometry_geojson, geometry_mode, timeout,
                )
        except CircuitBreakerError:
            return SumoResult(
                job_id=str(job_id),
                scenario=scenario or "",
                success=False,
                error_message="Physics circuit breaker open - too many recent failures",
                avg_speed_kph=0.0,
                avg_delay_sec=0.0,
                avg_waiting_time_sec=0.0,
                avg_trip_duration_sec=0.0,
                los_grade="N/A",
                congestion_index=0.0,
                total_trips=0,
                completed_trips=0,
                metrics_json="",
                traffic_side=traffic_side,
                design_family_id=design_family_id,
                mutation_mode=mutation_mode,
                geometry_mode=geometry_mode,
            )

    async def _run_sumo_simulation_inner(
        self,
        job_id: UUID,
        lat: float,
        lon: float,
        radius_m: int,
        duration_sec: int,
        total_vehicles: int,
        random_seed: int = 42,
        scenario: str | None = None,
        vehicle_mix: dict[str, float] | None = None,
        scenario_tuning: dict[str, object] | None = None,
        traffic_side: str | None = None,
        design_family_id: str | None = None,
        mutation_mode: str | None = None,
        geometry_geojson: dict | None = None,
        geometry_mode: str | None = None,
        timeout: float = 300.0,
    ) -> SumoResult:
        if not await self._ensure_connected() or not self.sumo_stub:
            return SumoResult(
                job_id=str(job_id),
                scenario=scenario or "",
                success=False,
                error_message="SUMO service unavailable",
                avg_speed_kph=0.0,
                avg_delay_sec=0.0,
                avg_waiting_time_sec=0.0,
                avg_trip_duration_sec=0.0,
                los_grade="N/A",
                congestion_index=0.0,
                total_trips=0,
                completed_trips=0,
                metrics_json="",
                traffic_side=traffic_side,
                design_family_id=design_family_id,
                mutation_mode=mutation_mode,
                geometry_mode=geometry_mode,
            )

        try:
            vehicle_mix_entries = []
            if isinstance(vehicle_mix, dict):
                for key, value in vehicle_mix.items():
                    try:
                        weight = float(value)
                    except Exception:
                        continue
                    if weight <= 0:
                        continue
                    vehicle_mix_entries.append(
                        physics_pb2.VehicleMixEntry(type_id=str(key), weight=weight)
                    )

            tuning_payload = None
            if isinstance(scenario_tuning, dict):
                vtypes = []
                raw_vtypes = scenario_tuning.get("vtypes") or {}
                if isinstance(raw_vtypes, list):
                    for entry in raw_vtypes:
                        if not isinstance(entry, dict):
                            continue
                        vtype_id = entry.get("type_id")
                        params = entry.get("params")
                        if not vtype_id or not isinstance(params, dict):
                            continue
                        params_map = {}
                        for key, value in params.items():
                            try:
                                params_map[str(key)] = float(value)
                            except Exception:
                                continue
                        if params_map:
                            vtypes.append(
                                physics_pb2.VTypeTuning(type_id=str(vtype_id), params=params_map)
                            )
                elif isinstance(raw_vtypes, dict):
                    for vtype_id, params in raw_vtypes.items():
                        if not isinstance(params, dict):
                            continue
                        params_map = {}
                        for key, value in params.items():
                            try:
                                params_map[str(key)] = float(value)
                            except Exception:
                                continue
                        if params_map:
                            vtypes.append(
                                physics_pb2.VTypeTuning(type_id=str(vtype_id), params=params_map)
                            )

                global_scaling_map = {}
                if isinstance(scenario_tuning.get("global_scaling"), dict):
                    for key, value in scenario_tuning.get("global_scaling", {}).items():
                        try:
                            global_scaling_map[str(key)] = float(value)
                        except Exception:
                            continue

                tuning_payload = physics_pb2.SumoScenarioTuning(
                    use_defaults=bool(scenario_tuning.get("use_defaults", True)),
                    global_scaling=global_scaling_map,
                    vtypes=vtypes,
                )

            request_kwargs = {
                "job_id": str(job_id),
                "lat": lat,
                "lon": lon,
                "radius_m": radius_m,
                "duration_sec": duration_sec,
                "total_vehicles": total_vehicles,
                "random_seed": random_seed,
                "scenario": scenario or "",
                "vehicle_mix": vehicle_mix_entries,
            }
            if tuning_payload is not None:
                request_kwargs["scenario_tuning"] = tuning_payload

            # Optional driving-side + design metadata (additive; older servers ignore unknown fields).
            if traffic_side in {"left", "right"}:
                request_kwargs["traffic_side"] = physics_pb2.TrafficSide.Value(
                    "TRAFFIC_SIDE_LEFT" if traffic_side == "left" else "TRAFFIC_SIDE_RIGHT"
                )
            if isinstance(design_family_id, str) and design_family_id.strip():
                request_kwargs["design_family_id"] = design_family_id.strip()
            if mutation_mode:
                mode_map = {
                    "NONE": "MUTATION_MODE_NONE",
                    "SUMO_MUTABLE": "MUTATION_MODE_SUMO_MUTABLE",
                    "PARAMETRIC_APPROX": "MUTATION_MODE_PARAMETRIC_APPROX",
                    "SVG_ONLY": "MUTATION_MODE_SVG_ONLY",
                }
                key = mode_map.get(str(mutation_mode).strip().upper())
                if key:
                    request_kwargs["mutation_mode"] = physics_pb2.MutationMode.Value(key)
            if isinstance(geometry_geojson, dict):
                try:
                    request_kwargs["geometry_geojson"] = json.dumps(geometry_geojson, ensure_ascii=False)
                except Exception:
                    pass
            if geometry_mode:
                geometry_mode_map = {
                    "osm_radius": "GEOMETRY_MODE_OSM_RADIUS",
                    "geojson_exact": "GEOMETRY_MODE_GEOJSON_EXACT",
                    "geojson_fallback": "GEOMETRY_MODE_GEOJSON_FALLBACK",
                }
                geometry_key = geometry_mode_map.get(str(geometry_mode).strip().lower())
                if geometry_key:
                    request_kwargs["geometry_mode"] = physics_pb2.GeometryMode.Value(geometry_key)

            request = physics_pb2.SumoSimulationRequest(**request_kwargs)
            response = await self.sumo_stub.RunSimulation(
                request, timeout=timeout, metadata=_GRPC_METADATA,
            )
            response_geometry_mode = getattr(response, "geometry_mode", 0)
            resolved_geometry_mode = (
                "geojson_exact"
                if response_geometry_mode == physics_pb2.GeometryMode.Value("GEOMETRY_MODE_GEOJSON_EXACT")
                else "geojson_fallback"
                if response_geometry_mode == physics_pb2.GeometryMode.Value("GEOMETRY_MODE_GEOJSON_FALLBACK")
                else "osm_radius"
                if response_geometry_mode == physics_pb2.GeometryMode.Value("GEOMETRY_MODE_OSM_RADIUS")
                else geometry_mode
            )
            return SumoResult(
                job_id=response.job_id,
                scenario=getattr(response, "scenario", "") or (scenario or ""),
                success=response.success,
                error_message=response.error_message or None,
                avg_speed_kph=response.avg_speed_kph,
                avg_delay_sec=response.avg_delay_sec,
                avg_waiting_time_sec=response.avg_waiting_time_sec,
                avg_trip_duration_sec=response.avg_trip_duration_sec,
                los_grade=response.los_grade or "N/A",
                congestion_index=response.congestion_index,
                total_trips=response.total_trips,
                completed_trips=response.completed_trips,
                metrics_json=response.metrics_json,
                traffic_side=("left" if getattr(response, "traffic_side", 0) == physics_pb2.TrafficSide.Value("TRAFFIC_SIDE_LEFT")
                              else "right" if getattr(response, "traffic_side", 0) == physics_pb2.TrafficSide.Value("TRAFFIC_SIDE_RIGHT")
                              else traffic_side),
                design_family_id=getattr(response, "design_family_id", "") or design_family_id,
                mutation_mode=(
                    "SUMO_MUTABLE" if getattr(response, "mutation_mode", 0) == physics_pb2.MutationMode.Value("MUTATION_MODE_SUMO_MUTABLE")
                    else "PARAMETRIC_APPROX" if getattr(response, "mutation_mode", 0) == physics_pb2.MutationMode.Value("MUTATION_MODE_PARAMETRIC_APPROX")
                    else "SVG_ONLY" if getattr(response, "mutation_mode", 0) == physics_pb2.MutationMode.Value("MUTATION_MODE_SVG_ONLY")
                    else "NONE" if getattr(response, "mutation_mode", 0) == physics_pb2.MutationMode.Value("MUTATION_MODE_NONE")
                    else mutation_mode
                ),
                geometry_mode=resolved_geometry_mode,
                geometry_fallback_used=bool(getattr(response, "geometry_fallback_used", False)),
                geometry_fallback_reason=getattr(response, "geometry_fallback_reason", "") or None,
            )
        except grpc.RpcError as exc:
            return SumoResult(
                job_id=str(job_id),
                scenario=scenario or "",
                success=False,
                error_message=str(exc),
                avg_speed_kph=0.0,
                avg_delay_sec=0.0,
                avg_waiting_time_sec=0.0,
                avg_trip_duration_sec=0.0,
                los_grade="N/A",
                congestion_index=0.0,
                total_trips=0,
                completed_trips=0,
                metrics_json="",
                traffic_side=traffic_side,
                design_family_id=design_family_id,
                mutation_mode=mutation_mode,
                geometry_mode=geometry_mode,
            )


_client: Optional[PhysicsClient] = None


def get_physics_client() -> PhysicsClient:
    global _client
    if _client is None:
        _client = PhysicsClient()
    return _client
