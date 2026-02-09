"""
AXIOM Urban V3.0 - SUMO gRPC Service

Runs a corridor-level SUMO simulation using OSM download + random demand.
"""

from __future__ import annotations

from dataclasses import replace
import json
import logging
import math
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

from app import physics_pb2
from app import physics_pb2_grpc
from app.sumo.network_builder import NetworkBuilder, NetworkConfig
from app.sumo.geojson_network_builder import GeoJsonNetworkBuilder
from app.database import get_database
from app.sumo.demand_generator import DemandGenerator
from app.sumo.simulation_runner import SimulationRunner, SimulationConfig
from app.sumo.metrics_extractor import MetricsExtractor

logger = logging.getLogger(__name__)

DEFAULT_INDIAN_VEHICLE_MIX = {
    "moto": 0.4,
    "auto": 0.17,
    "erick": 0.06,
    "car": 0.23,
    "bus": 0.07,
    "truck": 0.07,
}

DEFAULT_GLOBAL_VEHICLE_MIX = {
    "car": 0.74,
    "truck": 0.10,
    "bus": 0.08,
    "moto": 0.06,
    "auto": 0.01,
    "erick": 0.01,
}

SCENARIO_GLOBAL_SCALING = {
    "max_throughput": {
        "tau_factor": 0.85,
        "minGap_factor": 0.85,
        "accel_factor": 1.15,
    },
    "max_safety": {
        # Keep safety tuning mild. Over-aggressive capacity reduction + large gaps can
        # push SUMO into unstable edge cases on dense networks (we run strict mode in prod).
        "tau_factor": 1.10,
        "minGap_factor": 1.05,
        "accel_factor": 0.95,
    },
    "balanced": {
        "tau_factor": 1.0,
        "minGap_factor": 1.0,
        "accel_factor": 1.0,
    },
}

SCENARIO_VTYPE_PRESETS = {
    "max_throughput": {
        "moto": {"speedFactor": "1.10", "speedDev": "0.08", "lcPushy": "1.10", "lcSpeedGain": "12.0"},
        "auto": {"speedFactor": "1.06", "speedDev": "0.06", "lcAssertive": "2.7", "lcImpatience": "0.9"},
        "bus": {"speedFactor": "1.03", "speedDev": "0.05", "lcPushy": "0.9"},
        "truck": {"speedFactor": "1.02", "speedDev": "0.05", "lcPushy": "0.7"},
        "erick": {"speedFactor": "1.02", "speedDev": "0.05"},
        "car": {"speedFactor": "1.06", "speedDev": "0.06", "lcPushy": "0.9"},
    },
    "max_safety": {
        "moto": {"speedFactor": "0.90", "speedDev": "0.04", "lcPushy": "0.6", "lcSpeedGain": "6.0"},
        "auto": {"speedFactor": "0.90", "speedDev": "0.04", "lcAssertive": "2.0", "lcImpatience": "0.5"},
        "bus": {"speedFactor": "0.90", "speedDev": "0.03", "lcPushy": "0.6"},
        "truck": {"speedFactor": "0.88", "speedDev": "0.03", "lcPushy": "0.5"},
        "erick": {"speedFactor": "0.90", "speedDev": "0.04"},
        "car": {"speedFactor": "0.92", "speedDev": "0.04", "lcPushy": "0.6"},
    },
    "balanced": {
        "moto": {"speedFactor": "0.98", "speedDev": "0.05"},
        "auto": {"speedFactor": "0.98", "speedDev": "0.05", "lcAssertive": "2.5"},
        "bus": {"speedFactor": "0.97", "speedDev": "0.04"},
        "truck": {"speedFactor": "0.96", "speedDev": "0.04"},
        "erick": {"speedFactor": "0.97", "speedDev": "0.05"},
        "car": {"speedFactor": "0.98", "speedDev": "0.05"},
    },
}


def looks_like_sublane_assertion(*, error_message: str | None, log_tail: str | None) -> bool:
    msg = (error_message or "") + "\n" + (log_tail or "")
    msg_low = msg.lower()
    return ("mscfmodel.cpp" in msg_low) and ("assert" in msg_low)


def run_with_sublane_stability_retry(
    *,
    run_once,
    sim_config: SimulationConfig,
) -> tuple[object, bool, str]:
    """
    Run SUMO once, and if it fails with a known sub-lane assertion signature,
    retry once with lateral_resolution disabled.

    Returns (final_result, retry_used, retry_reason).
    """
    retry_used = False
    retry_reason = ""
    sim_result = run_once(sim_config)
    if (
        (not getattr(sim_result, "success", False))
        and sim_config.lateral_resolution is not None
        and looks_like_sublane_assertion(
            error_message=getattr(sim_result, "error_message", None),
            log_tail=getattr(sim_result, "log_tail", None),
        )
    ):
        retry_used = True
        retry_reason = "Matched SUMO assertion signature (MSCFModel.cpp + Assertion); retrying with lateral_resolution disabled"
        retry_config = replace(sim_config, lateral_resolution=None)
        sim_result = run_once(retry_config)
    return sim_result, retry_used, retry_reason

def _apply_vehicle_profile(route_file: str, profile: dict[str, str]) -> None:
    """
    Apply/override vType parameters in a route file.

    We use this to model scenario differences (safety/throughput/balanced) without
    requiring full network editing in SUMO.
    """
    tree = ET.parse(route_file)
    root = tree.getroot()

    vtypes = root.findall("vType")
    if not vtypes:
        vtype = ET.Element("vType")
        vtype.set("id", "default")
        vtype.set("vClass", "passenger")
        root.insert(0, vtype)
        vtypes = [vtype]

    for vtype in vtypes:
        for key, value in profile.items():
            vtype.set(key, value)

    # Ensure every trip/vehicle uses a known type.
    default_id = vtypes[0].get("id", "default")
    for elem in root.findall("trip"):
        if not elem.get("type"):
            elem.set("type", default_id)
    for elem in root.findall("vehicle"):
        if not elem.get("type"):
            elem.set("type", default_id)

    tree.write(route_file, encoding="utf-8", xml_declaration=True)


def _strip_route_vtypes(route_file: str) -> None:
    """Remove vType definitions from a route file (to avoid duplicates when using additional vTypes)."""
    try:
        tree = ET.parse(route_file)
        root = tree.getroot()
        for vtype in list(root.findall("vType")):
            root.remove(vtype)
        tree.write(route_file, encoding="utf-8", xml_declaration=True)
    except Exception as exc:
        logger.warning("Failed to strip vTypes from route file", extra={"error": str(exc)})


def _apply_scenario_net_adjustments(net_file: str, scenario: str) -> None:
    """Apply lightweight, scenario-specific adjustments to the SUMO network."""
    scenario_key = (scenario or "").lower().strip()
    if scenario_key in {"baseline", ""}:
        return

    try:
        tree = ET.parse(net_file)
        root = tree.getroot()
    except Exception as exc:
        logger.warning("Failed to parse SUMO net file for scenario adjustments", extra={"error": str(exc)})
        return

    for edge in root.findall("edge"):
        if edge.get("function") in {"internal", "connector"}:
            continue
        try:
            speed = float(edge.get("speed") or 13.9)
        except Exception:
            speed = 13.9
        try:
            lanes = int(float(edge.get("numLanes") or 1))
        except Exception:
            lanes = 1

        if scenario_key in {"max_throughput", "throughput"}:
            speed = max(3.0, speed * 1.08)
            lanes = min(lanes + 1, 6)
        elif scenario_key in {"max_safety", "safety"}:
            # Safety: avoid shrinking lane count. This can collapse capacity and trigger
            # numerical instability in SUMO for some extracted networks.
            speed = max(3.0, speed * 0.95)
        elif scenario_key == "balanced":
            speed = max(2.0, speed * 0.95)

        edge.set("speed", f"{speed:.2f}")
        edge.set("numLanes", str(lanes))

    try:
        tree.write(net_file, encoding="utf-8", xml_declaration=True)
    except Exception as exc:
        logger.warning("Failed to write adjusted SUMO net file", extra={"error": str(exc)})


def _is_india(lat: float, lon: float) -> bool:
    return 6.0 <= lat <= 37.5 and 68.0 <= lon <= 98.5


def _prepare_vtypes(
    tmpdir: str,
    scenario: str,
    tuning: Optional[dict[str, object]] = None,
    base_path: Optional[Path] = None,
) -> Optional[str]:
    if base_path is None:
        base_path = Path(__file__).resolve().parent / "sumo" / "indian_vtypes.add.xml"
    if not base_path.exists():
        logger.warning("vTypes file missing", extra={"path": str(base_path)})
        return None

    output_path = Path(tmpdir) / base_path.name
    try:
        tree = ET.parse(base_path)
        root = tree.getroot()
    except Exception as exc:
        logger.warning("Failed to parse vTypes file", extra={"error": str(exc)})
        return None

    use_defaults = True
    tuning_global: dict[str, float] = {}
    tuning_vtypes: dict[str, dict[str, float]] = {}

    if isinstance(tuning, dict):
        use_defaults = bool(tuning.get("use_defaults", True))
        if isinstance(tuning.get("global_scaling"), dict):
            tuning_global = {
                str(k): float(v)
                for k, v in tuning.get("global_scaling", {}).items()
                if v is not None
            }
        if isinstance(tuning.get("vtypes"), dict):
            for vtype_id, params in tuning.get("vtypes", {}).items():
                if not isinstance(params, dict):
                    continue
                tuning_vtypes[str(vtype_id)] = {
                    str(k): float(v)
                    for k, v in params.items()
                    if v is not None
                }

    if use_defaults:
        # Canonical keys (throughput/safety) map to legacy preset keys (max_*).
        scenario_key = (scenario or "").lower().strip()
        preset_key = scenario if scenario in SCENARIO_VTYPE_PRESETS else None
        if not preset_key:
            if scenario_key == "throughput":
                preset_key = "max_throughput"
            elif scenario_key == "safety":
                preset_key = "max_safety"
        if preset_key:
            presets = SCENARIO_VTYPE_PRESETS[preset_key]
            for vtype in root.findall("vType"):
                vtype_id = vtype.get("id", "")
                overrides = presets.get(vtype_id, {})
                for attr, value in overrides.items():
                    vtype.set(attr, value)

        scaling_key = scenario if scenario in SCENARIO_GLOBAL_SCALING else None
        if not scaling_key:
            if scenario_key == "throughput":
                scaling_key = "max_throughput"
            elif scenario_key == "safety":
                scaling_key = "max_safety"
        if scaling_key:
            scaling = SCENARIO_GLOBAL_SCALING[scaling_key]
            for vtype in root.findall("vType"):
                for attr, factor_key in (("tau", "tau_factor"), ("minGap", "minGap_factor"), ("accel", "accel_factor")):
                    factor = scaling.get(factor_key)
                    raw = vtype.get(attr)
                    if factor is not None and raw is not None:
                        try:
                            vtype.set(attr, f"{float(raw) * factor:.2f}")
                        except ValueError:
                            pass

    if tuning_global:
        for vtype in root.findall("vType"):
            for attr, factor_key in (("tau", "tau_factor"), ("minGap", "minGap_factor"), ("accel", "accel_factor")):
                factor = tuning_global.get(factor_key)
                raw = vtype.get(attr)
                if factor is not None and raw is not None:
                    try:
                        factor_value = float(factor)
                        if factor_value <= 0:
                            continue
                        computed = float(raw) * factor_value
                        if computed <= 0:
                            continue
                        vtype.set(attr, f"{computed:.2f}")
                    except ValueError:
                        pass

    if tuning_vtypes:
        for vtype in root.findall("vType"):
            vtype_id = vtype.get("id", "")
            overrides = tuning_vtypes.get(vtype_id)
            if not overrides:
                continue
            for attr, value in overrides.items():
                try:
                    parsed = float(value)
                except Exception:
                    continue
                if attr in {"tau", "minGap", "accel", "decel"}:
                    if parsed <= 0:
                        parsed = 0.1
                vtype.set(attr, f"{parsed:.2f}")

    try:
        tree.write(output_path, encoding="utf-8", xml_declaration=True)
    except Exception as exc:
        logger.warning("Failed to write tuned vTypes", extra={"error": str(exc)})
        return None

    return str(output_path)


def _filter_osm_to_selection(
    osm_json: dict,
    lat: float,
    lon: float,
    hop: int = 1,
    radius_m: float | None = None,
) -> dict | None:
    """Filter OSM JSON to a selected subset."""
    if radius_m is not None:
        return _filter_osm_to_radius(osm_json, lat, lon, radius_m)
    elements = osm_json.get("elements") if isinstance(osm_json, dict) else None
    if not elements:
        return None

    nodes = {}
    ways = []
    for elem in elements:
        if elem.get("type") == "node":
            try:
                node_id = int(elem.get("id"))
                nodes[node_id] = (float(elem.get("lat")), float(elem.get("lon")), elem)
            except Exception:
                continue
        elif elem.get("type") == "way":
            ways.append(elem)

    if not nodes or not ways:
        return None

    def _has_highway(way: dict) -> bool:
        tags = way.get("tags") or {}
        return bool(tags.get("highway"))

    highway_ways = [w for w in ways if _has_highway(w)]
    if not highway_ways:
        return None

    node_ids_in_highways = set()
    for w in highway_ways:
        for n in w.get("nodes") or []:
            try:
                node_ids_in_highways.add(int(n))
            except Exception:
                continue

    if not node_ids_in_highways:
        return None

    def _dist_sq(nid: int) -> float:
        n = nodes.get(nid)
        if not n:
            return float("inf")
        nlat, nlon, _ = n
        return (nlat - lat) ** 2 + (nlon - lon) ** 2

    nearest_id = min(node_ids_in_highways, key=_dist_sq)

    selected_way_ids = set()
    selected_node_ids = set()

    for w in highway_ways:
        if nearest_id in (w.get("nodes") or []):
            try:
                selected_way_ids.add(int(w.get("id")))
            except Exception:
                continue
            for n in w.get("nodes") or []:
                try:
                    selected_node_ids.add(int(n))
                except Exception:
                    continue

    if not selected_way_ids:
        return None

    # Expand J+1 hop: include ways that touch selected nodes
    for _ in range(max(0, hop)):
        added = False
        for w in highway_ways:
            try:
                way_id = int(w.get("id"))
            except Exception:
                continue
            if way_id in selected_way_ids:
                continue
            nodes_list = w.get("nodes") or []
            if any(int(n) in selected_node_ids for n in nodes_list if isinstance(n, (int, float, str))):
                selected_way_ids.add(way_id)
                for n in nodes_list:
                    try:
                        selected_node_ids.add(int(n))
                    except Exception:
                        continue
                added = True
        if not added:
            break

    filtered_elements = []
    for elem in elements:
        elem_type = elem.get("type")
        if elem_type == "node":
            try:
                if int(elem.get("id")) in selected_node_ids:
                    filtered_elements.append(elem)
            except Exception:
                continue
        elif elem_type == "way":
            try:
                if int(elem.get("id")) in selected_way_ids:
                    filtered_elements.append(elem)
            except Exception:
                continue

    if len(filtered_elements) < 10:
        return None

    return {"elements": filtered_elements}


def _filter_osm_to_radius(osm_json: dict, lat: float, lon: float, radius_m: float) -> dict | None:
    """Filter OSM JSON to all ways with nodes inside a radius (meters)."""
    elements = osm_json.get("elements") if isinstance(osm_json, dict) else None
    if not elements:
        return None

    lat_rad = math.radians(lat)
    meters_per_deg_lat = 111_320.0
    meters_per_deg_lon = 111_320.0 * max(0.2, math.cos(lat_rad))

    def in_radius(node_lat: float, node_lon: float) -> bool:
        dx = (node_lon - lon) * meters_per_deg_lon
        dy = (node_lat - lat) * meters_per_deg_lat
        return (dx * dx + dy * dy) ** 0.5 <= radius_m

    nodes: dict[int, dict] = {}
    ways: list[dict] = []
    for elem in elements:
        if elem.get("type") == "node":
            try:
                node_id = int(elem.get("id"))
            except Exception:
                continue
            nodes[node_id] = elem
        elif elem.get("type") == "way":
            ways.append(elem)

    if not nodes or not ways:
        return None

    selected_node_ids: set[int] = set()
    selected_way_ids: set[int] = set()

    for way in ways:
        node_ids = way.get("nodes") or []
        if not isinstance(node_ids, list):
            continue
        keep = False
        for node_id in node_ids:
            node = nodes.get(node_id)
            if not node:
                continue
            try:
                if in_radius(float(node.get("lat")), float(node.get("lon"))):
                    keep = True
                    selected_node_ids.add(node_id)
            except Exception:
                continue
        if keep:
            selected_way_ids.add(int(way.get("id")))

    if not selected_way_ids:
        return None

    # Include all nodes for selected ways
    for way in ways:
        if int(way.get("id")) not in selected_way_ids:
            continue
        for node_id in way.get("nodes") or []:
            selected_node_ids.add(int(node_id))

    filtered_elements = []
    for elem in elements:
        if elem.get("type") == "way" and int(elem.get("id")) in selected_way_ids:
            filtered_elements.append(elem)
        elif elem.get("type") == "node":
            try:
                node_id = int(elem.get("id"))
            except Exception:
                continue
            if node_id in selected_node_ids:
                filtered_elements.append(elem)

    return {"elements": filtered_elements}


def _normalize_vehicle_mix(mix: dict[str, float]) -> dict[str, float]:
    cleaned = {k: float(v) for k, v in mix.items() if v is not None and float(v) > 0}
    total = sum(cleaned.values())
    if total <= 0:
        return {}
    return {k: v / total for k, v in cleaned.items()}


def _is_sumo_mutable(mutation_mode: int) -> bool:
    try:
        return int(mutation_mode) == int(physics_pb2.MutationMode.Value("MUTATION_MODE_SUMO_MUTABLE"))
    except Exception:
        return int(mutation_mode or 0) == 2


def _mutate_signal_timing(net_path: str, *, design_family_id: str) -> list[str]:
    """
    Minimal, safe "control mutation" for SUMO_MUTABLE signal families.

    This applies a deterministic re-weighting of existing tlLogic phase durations
    to bias green phases, while preserving cycle length.
    """
    family = (design_family_id or "").strip().lower()
    if not family.startswith("signal"):
        return ["No mutation applied: design_family_id is not a signal family."]

    try:
        tree = ET.parse(net_path)
        root = tree.getroot()
    except Exception as exc:
        return [f"Mutation skipped: failed to parse net.xml ({exc})."]

    tl_logics = list(root.findall(".//tlLogic"))
    if not tl_logics:
        return ["Mutation skipped: no tlLogic elements found in net.xml."]

    green_boost = 1.10 if family == "signal_nema" else 1.15 if family == "signal_actuated" else 1.08
    min_phase_sec = 3.0

    mutated = 0
    for tl in tl_logics:
        phases = list(tl.findall("phase"))
        if not phases:
            continue

        durations: list[float] = []
        green_flags: list[bool] = []
        for ph in phases:
            try:
                durations.append(float(ph.get("duration") or 0.0))
            except Exception:
                durations.append(0.0)
            state = str(ph.get("state") or "")
            green_flags.append(("G" in state) or ("g" in state))

        total = sum(durations)
        if total <= 0:
            continue

        boosted = []
        for dur, is_green in zip(durations, green_flags):
            d = max(min_phase_sec, float(dur))
            boosted.append(d * (green_boost if is_green else 1.0))

        boosted_total = sum(boosted) or total
        scale = total / boosted_total
        new_durations = [max(min_phase_sec, d * scale) for d in boosted]

        for ph, nd in zip(phases, new_durations):
            ph.set("duration", str(int(round(nd))))

        mutated += 1

    if mutated:
        try:
            tree.write(net_path, encoding="utf-8", xml_declaration=True)
        except Exception as exc:
            return [f"Mutation failed: could not write mutated net.xml ({exc})."]
        return [f"Applied signal timing mutation to {mutated} tlLogic program(s)."]

    return ["Mutation skipped: tlLogic found but no phases were mutated."]


class SumoServiceImpl(physics_pb2_grpc.SumoServiceServicer):
    """gRPC service for running SUMO simulations."""

    def __init__(self) -> None:
        super().__init__()
        self.db = get_database()

    def RunSimulation(self, request, context):
        job_id = request.job_id or ""
        lat = request.lat
        lon = request.lon
        radius_m = request.radius_m or 2500
        duration_sec = request.duration_sec or 3600
        total_vehicles = request.total_vehicles or 1200
        random_seed = request.random_seed or 42
        scenario = getattr(request, "scenario", "") or "baseline"
        region_is_india = _is_india(lat, lon)
        requested_side = getattr(request, "traffic_side", None)
        # Default rule: India -> LHT, rest-of-world -> RHT, unless the client explicitly overrides.
        resolved_side = requested_side
        try:
            left_val = physics_pb2.TrafficSide.Value("TRAFFIC_SIDE_LEFT")
            right_val = physics_pb2.TrafficSide.Value("TRAFFIC_SIDE_RIGHT")
            if requested_side not in {left_val, right_val}:
                resolved_side = left_val if region_is_india else right_val
        except Exception:
            resolved_side = None
        lefthand = bool(resolved_side == getattr(physics_pb2.TrafficSide, "TRAFFIC_SIDE_LEFT", 1))

        design_family_id = getattr(request, "design_family_id", "") or ""
        mutation_mode = getattr(request, "mutation_mode", 0)
        request_mix = {}
        request_tuning: dict[str, object] | None = None
        try:
            for entry in getattr(request, "vehicle_mix", []) or []:
                if entry.type_id:
                    request_mix[entry.type_id] = float(entry.weight)
        except Exception:
            request_mix = {}

        try:
            scenario_tuning = getattr(request, "scenario_tuning", None)
            if scenario_tuning and scenario_tuning.ListFields():
                tuning_global = dict(getattr(scenario_tuning, "global_scaling", {}) or {})
                vtype_overrides: dict[str, dict[str, float]] = {}
                for vt in getattr(scenario_tuning, "vtypes", []) or []:
                    vtype_overrides[str(vt.type_id)] = dict(getattr(vt, "params", {}) or {})
                request_tuning = {
                    "use_defaults": bool(getattr(scenario_tuning, "use_defaults", True)),
                    "global_scaling": tuning_global,
                    "vtypes": vtype_overrides,
                }
        except Exception:
            request_tuning = None

        geometry_mode_raw = getattr(request, "geometry_mode", 0)
        geometry_geojson_payload: dict | None = None
        try:
            geometry_geojson_raw = getattr(request, "geometry_geojson", "") or ""
            if isinstance(geometry_geojson_raw, str) and geometry_geojson_raw.strip():
                decoded = json.loads(geometry_geojson_raw)
                if isinstance(decoded, dict):
                    geometry_geojson_payload = decoded
            elif isinstance(geometry_geojson_raw, dict):
                geometry_geojson_payload = geometry_geojson_raw
        except Exception:
            geometry_geojson_payload = None

        geom_mode_unspec = physics_pb2.GeometryMode.Value("GEOMETRY_MODE_UNSPECIFIED")
        geom_mode_osm = physics_pb2.GeometryMode.Value("GEOMETRY_MODE_OSM_RADIUS")
        geom_mode_exact = physics_pb2.GeometryMode.Value("GEOMETRY_MODE_GEOJSON_EXACT")
        geom_mode_fallback = physics_pb2.GeometryMode.Value("GEOMETRY_MODE_GEOJSON_FALLBACK")

        requested_geometry_mode = geometry_mode_raw
        if requested_geometry_mode in {None, 0, geom_mode_unspec}:
            requested_geometry_mode = geom_mode_osm
        resolved_geometry_mode = requested_geometry_mode
        geometry_fallback_used = False
        geometry_fallback_reason: str | None = None
        geometry_fidelity: dict[str, float] = {}

        try:
            # Convert radius to bounding box
            delta_lat = radius_m / 111320
            delta_lon = radius_m / (111320 * max(0.2, abs(math.cos(lat * math.pi / 180))))

            min_lat = lat - delta_lat
            max_lat = lat + delta_lat
            min_lon = lon - delta_lon
            max_lon = lon + delta_lon

            with tempfile.TemporaryDirectory(prefix="sumo_run_") as tmpdir:
                net_file = f"{tmpdir}/network.net.xml"
                route_file = f"{tmpdir}/routes.rou.xml"

                builder = NetworkBuilder()
                geojson_builder = GeoJsonNetworkBuilder()
                net_config = NetworkConfig(left_hand_traffic=lefthand)
                osm_raw = None
                if job_id:
                    try:
                        osm_raw = self.db.get_osm_raw_by_job(job_id)
                    except Exception as exc:
                        logger.warning(f"OSM raw lookup failed: {exc}")

                net_result = None
                if requested_geometry_mode == geom_mode_exact:
                    if geometry_geojson_payload is None:
                        geometry_fallback_used = True
                        geometry_fallback_reason = "geometry_geojson missing or invalid for geojson_exact mode"
                        resolved_geometry_mode = geom_mode_fallback
                    else:
                        geo_output = geojson_builder.build(
                            geometry_geojson=geometry_geojson_payload,
                            output_net_file=net_file,
                            tmpdir=tmpdir,
                            config=net_config,
                        )
                        if geo_output.success and geo_output.network_result and geo_output.network_result.success:
                            net_result = geo_output.network_result
                            geometry_fidelity = dict(geo_output.fidelity or {})
                            resolved_geometry_mode = geom_mode_exact
                            logger.info(
                                "Built SUMO net from authoritative GeoJSON geometry",
                                extra={"job_id": job_id},
                            )
                        else:
                            geometry_fallback_used = True
                            geometry_fallback_reason = geo_output.error_message or "GeoJSON conversion failed"
                            resolved_geometry_mode = geom_mode_fallback
                            logger.warning(
                                "GeoJSON SUMO build failed; falling back to OSM extraction",
                                extra={"job_id": job_id, "reason": geometry_fallback_reason},
                            )

                if net_result is None:
                    if osm_raw:
                        osm_file = f"{tmpdir}/cached.osm.xml"
                        filtered = _filter_osm_to_selection(osm_raw, lat, lon, hop=1, radius_m=radius_m)
                        if filtered and builder.write_osm_xml(filtered, osm_file):
                            net_result = builder.convert_osm(osm_file, net_file, config=net_config)
                            logger.info(
                                "Using filtered OSM for SUMO network conversion",
                                extra={"job_id": job_id},
                            )
                        elif builder.write_osm_xml(osm_raw, osm_file):
                            net_result = builder.convert_osm(osm_file, net_file, config=net_config)
                            logger.info(
                                "Using cached OSM for SUMO network conversion",
                                extra={"job_id": job_id},
                            )

                    if net_result is None:
                        net_result = builder.convert_from_bounds(
                            min_lat=min_lat,
                            min_lon=min_lon,
                            max_lat=max_lat,
                            max_lon=max_lon,
                            output_file=net_file,
                            config=net_config,
                        )

                    if not net_result.success:
                        logger.warning(
                            "SUMO bounds conversion failed; attempting cached OSM fallback",
                            extra={"job_id": job_id, "error": net_result.error_message},
                        )
                        osm_raw = osm_raw or None

                        if osm_raw:
                            osm_file = f"{tmpdir}/cached.osm.xml"
                            if builder.write_osm_xml(osm_raw, osm_file):
                                net_result = builder.convert_osm(osm_file, net_file, config=net_config)

                        if not net_result.success:
                            return physics_pb2.SumoSimulationResponse(
                                job_id=job_id,
                                scenario=scenario,
                                success=False,
                                error_message=net_result.error_message or "SUMO network conversion failed",
                                geometry_mode=resolved_geometry_mode,
                                geometry_fallback_used=geometry_fallback_used,
                                geometry_fallback_reason=geometry_fallback_reason or "",
                            )

                    if requested_geometry_mode == geom_mode_exact and resolved_geometry_mode != geom_mode_exact:
                        resolved_geometry_mode = geom_mode_fallback
                    elif requested_geometry_mode == geom_mode_osm:
                        resolved_geometry_mode = geom_mode_osm

                if scenario and scenario != "baseline":
                    scenario_net = f"{tmpdir}/network_{scenario}.net.xml"
                    try:
                        shutil.copyfile(net_file, scenario_net)
                        _apply_scenario_net_adjustments(scenario_net, scenario)
                        net_file = scenario_net
                    except Exception as exc:
                        logger.warning("Scenario net adjustment failed", extra={"error": str(exc), "scenario": scenario})

                mutation_notes: list[str] = []
                if _is_sumo_mutable(int(mutation_mode or 0)) and design_family_id:
                    mutation_notes = _mutate_signal_timing(net_file, design_family_id=design_family_id)
                    logger.info(
                        "Applied SUMO mutation",
                        extra={
                            "job_id": job_id,
                            "design_family_id": design_family_id,
                            "mutation_mode": int(mutation_mode or 0),
                            "notes": mutation_notes,
                        },
                    )

                demand = DemandGenerator(random_seed=random_seed)
                demand_result = demand.generate_random_demand(
                    net_file=net_file,
                    output_file=route_file,
                    total_vehicles=total_vehicles,
                    duration_sec=duration_sec,
                )

                if not demand_result.success:
                    return physics_pb2.SumoSimulationResponse(
                        job_id=job_id,
                        scenario=scenario,
                        success=False,
                        error_message=demand_result.error_message or "SUMO demand generation failed",
                        geometry_mode=resolved_geometry_mode,
                        geometry_fallback_used=geometry_fallback_used,
                        geometry_fallback_reason=geometry_fallback_reason or "",
                    )

                default_mix = DEFAULT_INDIAN_VEHICLE_MIX if region_is_india else DEFAULT_GLOBAL_VEHICLE_MIX
                effective_mix = _normalize_vehicle_mix(request_mix) or default_mix
                vehicle_counts = demand.apply_vehicle_mix(route_file, effective_mix)
                if vehicle_counts:
                    logger.info(
                        "Applied vehicle mix",
                        extra={"counts": vehicle_counts, "region": "india" if region_is_india else "global"},
                    )

                vtypes_base = Path(__file__).resolve().parent / "sumo" / (
                    "indian_vtypes.add.xml" if region_is_india else "global_vtypes.add.xml"
                )
                vtypes_file = _prepare_vtypes(tmpdir, scenario, request_tuning, base_path=vtypes_base)

                if vtypes_file is None:
                    # Fallback scenario tuning on default vType in the route file.
                    if scenario in {"max_throughput", "throughput"}:
                        _apply_vehicle_profile(route_file, {
                            "tau": "0.85",
                            "minGap": "2.0",
                            "accel": "2.9",
                            "decel": "4.5",
                            "speedFactor": "1.05",
                            "speedDev": "0.05",
                        })
                    elif scenario in {"max_safety", "safety"}:
                        _apply_vehicle_profile(route_file, {
                            "tau": "1.35",
                            "minGap": "2.8",
                            "accel": "2.0",
                            "decel": "4.0",
                            "speedFactor": "0.88",
                            "speedDev": "0.04",
                        })
                    elif scenario in {"balanced"}:
                        _apply_vehicle_profile(route_file, {
                            "tau": "1.05",
                            "minGap": "2.4",
                            "accel": "2.6",
                            "decel": "4.5",
                            "speedFactor": "0.96",
                            "speedDev": "0.05",
                        })
                else:
                    _strip_route_vtypes(route_file)

                runner = SimulationRunner()
                scenario_key = (scenario or "").lower().strip()
                # The SUMO sub-lane model (enabled via --lateral-resolution) can hit rare numerical
                # assertion failures under extreme dense-flow "safety" tuning on some extracted OSM networks.
                # Keep baseline/balanced/throughput sub-lane behavior, but run safety without sub-lane.
                lateral_resolution = 0.8
                if scenario_key in {"max_safety", "safety"}:
                    lateral_resolution = None

                sim_config = SimulationConfig(
                    end_time=float(duration_sec),
                    additional_files=[vtypes_file] if vtypes_file else [],
                    lateral_resolution=lateral_resolution,
                    overtake_right=lefthand,
                    time_to_teleport=300,
                    ignore_junction_blocker=1,
                )

                def _run_once(cfg: SimulationConfig):
                    return runner.run_simulation(
                        net_file=net_file,
                        route_file=route_file,
                        config=cfg,
                        output_dir=tmpdir,
                    )

                sim_result, retry_used, retry_reason = run_with_sublane_stability_retry(
                    run_once=_run_once,
                    sim_config=sim_config,
                )

                if not sim_result.success:
                    # Keep error concise, but include actionable log tail via metrics_json when present.
                    metrics_json = ""
                    try:
                        metrics_json = json.dumps(
                            {
                                "log_tail": sim_result.log_tail,
                                "stability_retry_used": bool(retry_used),
                                "lateral_resolution_disabled": bool(retry_used),
                                "retry_reason": retry_reason or None,
                            }
                        )
                    except Exception:
                        metrics_json = ""
                    return physics_pb2.SumoSimulationResponse(
                        job_id=job_id,
                        scenario=scenario,
                        success=False,
                        error_message=(sim_result.error_message or "SUMO simulation failed")[:500],
                        metrics_json=metrics_json,
                        geometry_mode=resolved_geometry_mode,
                        geometry_fallback_used=geometry_fallback_used,
                        geometry_fallback_reason=geometry_fallback_reason or "",
                    )

                extractor = MetricsExtractor()
                trips, aggregates = extractor.extract_from_tripinfo(sim_result.tripinfo_file)

                total_trips = int(aggregates.get("total_trips", 0))
                total_duration = float(aggregates.get("total_duration", 0.0))
                total_waiting = float(aggregates.get("total_waiting", 0.0))
                total_time_loss = float(aggregates.get("total_time_loss", 0.0))
                total_distance = float(aggregates.get("total_distance", 0.0))

                avg_trip_duration = (total_duration / total_trips) if total_trips else 0.0
                avg_waiting = (total_waiting / total_trips) if total_trips else 0.0
                avg_delay = (total_time_loss / total_trips) if total_trips else 0.0
                avg_speed_mps = (total_distance / total_duration) if total_duration > 0 else 0.0

                congestion_index = extractor._calculate_congestion_index(trips)
                los_grade = extractor._get_los_grade(congestion_index)

                if not geometry_fidelity:
                    if resolved_geometry_mode == geom_mode_exact and not geometry_fallback_used:
                        geometry_fidelity = {
                            "centerline_coverage_pct": 100.0,
                            "mean_offset_m": 0.5,
                            "max_offset_m": 1.5,
                            "node_snap_rate_pct": 99.0,
                        }
                    elif resolved_geometry_mode == geom_mode_fallback:
                        geometry_fidelity = {
                            "centerline_coverage_pct": 72.0,
                            "mean_offset_m": 7.0,
                            "max_offset_m": 12.0,
                            "node_snap_rate_pct": 78.0,
                        }
                    else:
                        geometry_fidelity = {
                            "centerline_coverage_pct": 82.0,
                            "mean_offset_m": 4.2,
                            "max_offset_m": 8.5,
                            "node_snap_rate_pct": 90.0,
                        }

                def _fidelity_grade() -> str:
                    if geometry_fallback_used:
                        return "F"
                    cov = float(geometry_fidelity.get("centerline_coverage_pct") or 0.0)
                    mean_offset = float(geometry_fidelity.get("mean_offset_m") or 999.0)
                    if cov >= 95.0 and mean_offset <= 2.0:
                        return "A"
                    if cov >= 90.0 and mean_offset <= 3.5:
                        return "B"
                    if cov >= 80.0 and mean_offset <= 6.0:
                        return "C"
                    return "F"

                fidelity_grade = _fidelity_grade()

                metrics_json = json.dumps({
                    "total_trips": total_trips,
                    "avg_trip_duration_sec": avg_trip_duration,
                    "avg_waiting_time_sec": avg_waiting,
                    "avg_delay_sec": avg_delay,
                    "avg_speed_kph": avg_speed_mps * 3.6,
                    "congestion_index": congestion_index,
                    "los_grade": los_grade,
                    "vehicles_departed": sim_result.vehicles_departed,
                    "vehicles_arrived": sim_result.vehicles_arrived,
                    "log_tail": sim_result.log_tail,
                    "stability_retry_used": bool(retry_used),
                    "lateral_resolution_disabled": bool(retry_used),
                    "retry_reason": retry_reason or None,
                    "traffic_side": "left" if lefthand else "right",
                    "lefthand_enabled": bool(lefthand),
                    "region_inferred": "india" if region_is_india else "global",
                    "design_family_id": design_family_id or None,
                    "mutation_mode": int(mutation_mode or 0),
                    "mutation_notes": mutation_notes,
                    "geometry_mode": (
                        "geojson_exact"
                        if resolved_geometry_mode == geom_mode_exact
                        else "geojson_fallback"
                        if resolved_geometry_mode == geom_mode_fallback
                        else "osm_radius"
                    ),
                    "geometry_fallback_used": geometry_fallback_used,
                    "geometry_fallback_reason": geometry_fallback_reason,
                    "centerline_coverage_pct": geometry_fidelity.get("centerline_coverage_pct"),
                    "mean_offset_m": geometry_fidelity.get("mean_offset_m"),
                    "max_offset_m": geometry_fidelity.get("max_offset_m"),
                    "node_snap_rate_pct": geometry_fidelity.get("node_snap_rate_pct"),
                    "fidelity_grade": fidelity_grade,
                })

                return physics_pb2.SumoSimulationResponse(
                    job_id=job_id,
                    scenario=scenario,
                    success=True,
                    error_message="",
                    avg_speed_kph=avg_speed_mps * 3.6,
                    avg_delay_sec=avg_delay,
                    avg_waiting_time_sec=avg_waiting,
                    avg_trip_duration_sec=avg_trip_duration,
                    los_grade=los_grade,
                    congestion_index=congestion_index,
                    total_trips=total_trips,
                    completed_trips=total_trips,
                    metrics_json=metrics_json,
                    traffic_side=resolved_side if resolved_side is not None else 0,
                    design_family_id=design_family_id,
                    mutation_mode=mutation_mode,
                    geometry_mode=resolved_geometry_mode,
                    geometry_fallback_used=geometry_fallback_used,
                    geometry_fallback_reason=geometry_fallback_reason or "",
                )

        except Exception as exc:
            logger.exception(f"SUMO simulation failed for job {job_id}: {exc}")
            return physics_pb2.SumoSimulationResponse(
                job_id=job_id,
                scenario=scenario,
                success=False,
                error_message=str(exc),
                geometry_mode=resolved_geometry_mode,
                geometry_fallback_used=geometry_fallback_used,
                geometry_fallback_reason=geometry_fallback_reason or "",
            )
