"""
AXIOM Urban - Calibration Service

Async pipeline steps:
1) Extract observed flow (vehicles/hour) from a short video sample using YOLO detections
2) Fit SUMO vType parameters (sigma, minGap) by running short baseline SUMO sims and minimizing throughput error
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.infrastructure.database.models.calibration import CalibrationRun
from app.infrastructure.external.physics_client import PhysicsClient
from app.infrastructure.storage.local import LocalStorageService

logger = get_logger(__name__)


_DEFAULT_VTYPES = ("car", "moto", "auto", "bus", "truck", "erick")


@dataclass(frozen=True)
class _Track:
    cx: float
    cy: float
    last_seen: int
    side: int
    last_count_frame: int


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _extract_observed_flow_vph(
    video_path: str,
    *,
    sample_seconds: int,
    max_fps: int,
) -> tuple[float | None, dict[str, Any]]:
    """
    Best-effort YOLO-based flow estimate. Returns (flow_vph, meta).

    If dependencies are missing or video cannot be read, returns (None, meta) with error.
    """
    meta: dict[str, Any] = {
        "sample_seconds": int(sample_seconds),
        "max_fps": int(max_fps),
    }

    try:
        import cv2  # type: ignore[import-not-found]
    except Exception as exc:
        meta["error"] = f"opencv-python-headless unavailable: {exc}"
        return None, meta

    try:
        from ultralytics import YOLO  # type: ignore[import-not-found]
    except Exception as exc:
        meta["error"] = f"ultralytics unavailable: {exc}"
        return None, meta

    model_path = (os.getenv("CALIBRATION_YOLO_MODEL_PATH") or "yolov8n.pt").strip()
    meta["model_path"] = model_path

    try:
        model = YOLO(model_path)
    except Exception as exc:
        meta["error"] = f"Failed to load YOLO model: {exc}"
        return None, meta

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        meta["error"] = "Failed to open video"
        return None, meta

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 30.0
    meta["fps"] = fps
    interval = int(max(1, round(fps / max(1, int(max_fps)))))
    meta["frame_interval"] = interval

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if width and height:
        meta["frame_size"] = {"w": width, "h": height}
    line_y = int((height or 720) * 0.55)
    meta["count_line_y_px"] = line_y

    # Simple centroid tracker (YOLO detections only; avoids heavy tracker deps).
    next_id = 1
    tracks: dict[int, _Track] = {}
    crossings = 0
    processed = 0
    frame_idx = 0
    max_frames = int(max(1, math.ceil(sample_seconds * fps)))

    # Distance threshold scales with frame size.
    dist_thresh = max(25.0, min(90.0, (min(width, height) or 720) * 0.06))
    meta["track_dist_thresh_px"] = round(dist_thresh, 1)
    max_age = int(max(3, round((fps / interval) * 1.5)))

    try:
        while processed < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            frame_idx += 1
            if frame_idx % interval != 0:
                continue

            processed += 1

            # YOLO inference
            try:
                results = model.predict(frame, verbose=False, conf=0.25)
            except Exception as exc:
                meta["error"] = f"YOLO inference failed: {exc}"
                break

            dets: list[tuple[float, float]] = []
            if results:
                r0 = results[0]
                boxes = getattr(r0, "boxes", None)
                if boxes is not None:
                    xyxy = getattr(boxes, "xyxy", None)
                    if xyxy is not None:
                        for box in xyxy.tolist():
                            if not isinstance(box, list) or len(box) < 4:
                                continue
                            x1, y1, x2, y2 = box[:4]
                            cx = (float(x1) + float(x2)) / 2.0
                            cy = (float(y1) + float(y2)) / 2.0
                            dets.append((cx, cy))

            # Greedy matching
            used_det = set()
            new_tracks: dict[int, _Track] = {}
            for tid, tr in tracks.items():
                best_j = None
                best_d = None
                for j, (cx, cy) in enumerate(dets):
                    if j in used_det:
                        continue
                    d = math.hypot(cx - tr.cx, cy - tr.cy)
                    if best_d is None or d < best_d:
                        best_d = d
                        best_j = j
                if best_j is None or best_d is None or best_d > dist_thresh:
                    # Keep alive briefly
                    if (processed - tr.last_seen) <= max_age:
                        new_tracks[tid] = tr
                    continue

                used_det.add(best_j)
                cx, cy = dets[best_j]
                side = -1 if cy < line_y else 1
                prev_side = tr.side
                # Count when crossing the line with hysteresis and cooldown.
                if prev_side != 0 and side != prev_side:
                    if (processed - tr.last_count_frame) >= 5 and abs(cy - line_y) >= 8:
                        crossings += 1
                        new_tracks[tid] = _Track(cx=cx, cy=cy, last_seen=processed, side=side, last_count_frame=processed)
                        continue
                new_tracks[tid] = _Track(cx=cx, cy=cy, last_seen=processed, side=side, last_count_frame=tr.last_count_frame)

            # New tracks for unmatched detections
            for j, (cx, cy) in enumerate(dets):
                if j in used_det:
                    continue
                side = -1 if cy < line_y else 1
                tid = next_id
                next_id += 1
                new_tracks[tid] = _Track(cx=cx, cy=cy, last_seen=processed, side=side, last_count_frame=-10_000)

            tracks = new_tracks
    finally:
        cap.release()

    observed_seconds = (processed * interval) / max(1e-6, fps)
    meta["processed_frames"] = processed
    meta["crossings"] = crossings
    meta["observed_seconds"] = round(observed_seconds, 3)

    if observed_seconds <= 0 or crossings <= 0:
        return None, meta

    flow_vph = (crossings / observed_seconds) * 3600.0
    return float(flow_vph), meta


async def run_calibration(*, calibration_id: UUID, session: AsyncSession) -> None:
    """
    Worker entrypoint: run one calibration job end-to-end.
    """
    run = await session.scalar(select(CalibrationRun).where(CalibrationRun.id == calibration_id))
    if not run:
        logger.warning("CalibrationRun not found", extra={"calibration_id": str(calibration_id)})
        return

    if run.status in {"running"}:
        return

    # Mark running
    run.status = "running"
    run.started_at = _utcnow()
    run.error_message = None
    await session.commit()

    try:
        # Resolve video path
        storage = LocalStorageService()
        video_path = str(storage.base_path / str(run.video_storage_path))

        observed_meta = run.observed_meta if isinstance(run.observed_meta, dict) else {}
        sample_seconds = int(observed_meta.get("sample_seconds") or 60)
        max_fps = int(observed_meta.get("max_fps") or 10)

        flow_vph, flow_meta = _extract_observed_flow_vph(
            video_path,
            sample_seconds=int(_clamp(sample_seconds, 5, 600)),
            max_fps=int(_clamp(max_fps, 1, 30)),
        )

        observed_meta = {**observed_meta, **flow_meta}
        run.observed_meta = observed_meta
        run.observed_flow_vph = float(flow_vph) if flow_vph is not None else None
        await session.commit()

        # Optional SUMO tuning if we have a location context.
        lat = observed_meta.get("lat")
        lon = observed_meta.get("lon")
        radius_m = observed_meta.get("radius_m")
        if lat is None or lon is None or radius_m is None or flow_vph is None or flow_vph <= 0:
            run.status = "completed"
            run.completed_at = _utcnow()
            if flow_vph is None:
                run.error_message = run.error_message or "Observed flow extraction did not produce a usable value."
            await session.commit()
            return

        duration_sec = int(os.getenv("CALIBRATION_SUMO_DURATION_SEC") or 600)
        duration_sec = int(_clamp(duration_sec, 120, 1200))
        hours = max(1e-6, duration_sec / 3600.0)
        total_vehicles = int(_clamp(float(flow_vph) * hours * 1.6, 500, 20000))

        physics = PhysicsClient()

        # Parameter search (bounded for determinism).
        sigma_grid = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
        mingap_grid = [0.4, 0.8, 1.2, 1.6, 2.0]

        best: dict[str, Any] | None = None
        best_err = None
        runs_used = 0

        async def _eval(sigma: float, min_gap: float) -> dict[str, Any] | None:
            nonlocal runs_used
            vtypes = {vt: {"sigma": float(sigma), "minGap": float(min_gap)} for vt in _DEFAULT_VTYPES}
            scenario_tuning = {"use_defaults": True, "vtypes": vtypes}
            res = await physics.run_sumo_simulation(
                job_id=calibration_id,  # deterministic per calibration
                lat=float(lat),
                lon=float(lon),
                radius_m=int(radius_m),
                duration_sec=duration_sec,
                total_vehicles=total_vehicles,
                random_seed=int(calibration_id.int % 100000),
                scenario="baseline",
                scenario_tuning=scenario_tuning,
                traffic_side=None,
                geometry_mode=str(observed_meta.get("geometry_mode") or "osm_radius"),
                geometry_geojson=observed_meta.get("geometry_geojson"),
                timeout=240.0,
            )
            runs_used += 1
            if not res.success:
                return None
            sim_throughput_vph = float(res.completed_trips or 0) / hours
            err_pct = abs(sim_throughput_vph - float(flow_vph)) / max(1e-6, float(flow_vph))
            return {
                "sigma": float(sigma),
                "minGap": float(min_gap),
                "sim_throughput_vph": sim_throughput_vph,
                "error_pct": float(err_pct),
                "vtypes": vtypes,
            }

        max_runs = int(_clamp(float(os.getenv("CALIBRATION_SUMO_MAX_RUNS") or 20), 8, 40))
        for sigma in sigma_grid:
            for min_gap in mingap_grid:
                if runs_used >= max_runs:
                    break
                candidate = await _eval(sigma, min_gap)
                if not candidate:
                    continue
                err = float(candidate["error_pct"])
                if best_err is None or err < best_err:
                    best_err = err
                    best = candidate
            if runs_used >= max_runs:
                break

        # Refinement around best
        if best and runs_used < max_runs:
            s0 = float(best["sigma"])
            g0 = float(best["minGap"])
            refine = []
            for ds in (-0.1, 0.0, 0.1):
                for dg in (-0.2, 0.0, 0.2):
                    if ds == 0.0 and dg == 0.0:
                        continue
                    refine.append((round(_clamp(s0 + ds, 0.2, 1.2), 2), round(_clamp(g0 + dg, 0.2, 3.0), 2)))
            # Dedup, deterministic order
            seen = set()
            refine_unique = []
            for s, g in refine:
                if (s, g) in seen:
                    continue
                seen.add((s, g))
                refine_unique.append((s, g))

            for sigma, min_gap in refine_unique:
                if runs_used >= max_runs:
                    break
                candidate = await _eval(sigma, min_gap)
                if not candidate:
                    continue
                err = float(candidate["error_pct"])
                if best_err is None or err < best_err:
                    best_err = err
                    best = candidate
                if best_err is not None and best_err <= 0.05:
                    break

        if best is None:
            run.status = "failed"
            run.completed_at = _utcnow()
            run.error_message = "SUMO calibration failed: no successful simulation runs"
            await session.commit()
            return

        run.calibrated_vtype_params = {
            "vtypes": best["vtypes"],
            "applies_to_scenarios": ["baseline", "balanced", "throughput", "safety"],
            "note": "Derived from video observed flow; apply as vType overrides unless user overrides are provided.",
        }
        run.sumo_fit_meta = {
            "scenario": "baseline",
            "duration_sec": duration_sec,
            "total_vehicles": total_vehicles,
            "runs_used": runs_used,
            "best_error_pct": best_err,
            "best_sim_throughput_vph": best.get("sim_throughput_vph"),
            "target_observed_flow_vph": float(flow_vph),
        }

        run.status = "completed"
        run.completed_at = _utcnow()
        await session.commit()

    except Exception as exc:
        logger.exception("Calibration failed", extra={"calibration_id": str(calibration_id), "error": str(exc)})
        run.status = "failed"
        run.completed_at = _utcnow()
        run.error_message = str(exc)
        await session.commit()

