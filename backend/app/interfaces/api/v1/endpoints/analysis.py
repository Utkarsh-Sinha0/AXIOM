"""
AXIOM Urban V3.0 - Analysis Endpoints

Endpoints for corridor analysis workflows and Braess paradox detection.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.analysis_service import AnalysisService
from app.application.services.geocoding import ReverseGeocoder
from app.agent.orchestrator import run_analysis
from app.infrastructure.cache.redis import CacheService
from app.infrastructure.messaging.job_queue import JobQueue
from app.infrastructure.database.session import async_session_maker
from app.core.logging import get_logger
from app.core.config import get_settings
from app.infrastructure.database.session import get_db

logger = get_logger(__name__)
router = APIRouter()

MAX_GEOMETRY_GEOJSON_BYTES = 5 * 1024 * 1024
MAX_GEOMETRY_FEATURES = 200


def _is_india_bbox(lat: float, lon: float) -> bool:
    # Conservative bbox used elsewhere in the system; avoids a hard geocoder dependency.
    return 6.0 <= float(lat) <= 37.5 and 68.0 <= float(lon) <= 98.5


async def _infer_country_name(lat: float, lon: float) -> str | None:
    try:
        geocoder = ReverseGeocoder()
        location = await geocoder.get_location(lat, lon)
        country = (location.country or "").strip()
        return country or None
    except Exception:
        return None


async def _resolve_country_and_traffic_side(
    *,
    lat: float,
    lon: float,
    requested_country: str | None,
    requested_side: TrafficSidePayload | str | None,
) -> tuple[str, TrafficSidePayload]:
    country = (requested_country or "").strip() or None
    if not country:
        country = await _infer_country_name(lat, lon)
    if not country:
        country = "India" if _is_india_bbox(lat, lon) else "Global"

    if isinstance(requested_side, TrafficSidePayload):
        side = requested_side
    else:
        side_str = str(requested_side or "").strip().lower()
        side = TrafficSidePayload(side_str) if side_str in {"auto", "left", "right"} else TrafficSidePayload.AUTO

    if side == TrafficSidePayload.AUTO:
        side = TrafficSidePayload.LEFT if country.lower() == "india" else TrafficSidePayload.RIGHT

    return country, side


class VTypeTuningPayload(BaseModel):
    type_id: str
    params: dict[str, float] = Field(default_factory=dict)


class ScenarioTuningPayload(BaseModel):
    scenario: str
    global_scaling: dict[str, float] | None = None
    vtypes: list[VTypeTuningPayload] | None = None


class SumoTuningPayload(BaseModel):
    enabled: bool = False
    use_defaults: bool = True
    scenarios: list[ScenarioTuningPayload] | None = None


class HeavyVehiclePolicy(BaseModel):
    """Policy controls for heavy vehicles during peak vs night windows."""

    mode: str = Field(default="standard", description="standard, night_only, or peak_restricted")
    truck_daytime_factor: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Multiplier applied to truck share during daytime peaks (0-1).",
    )


class PeakTimeRange(BaseModel):
    """Custom peak time range entry (24h local time)."""

    start: str = Field(..., description="Start time (HH:MM)")
    end: str = Field(..., description="End time (HH:MM)")


class RoadClassFiltersPayload(BaseModel):
    """Optional OSM road class include filters."""

    classes: list[str] = Field(default_factory=list)
    include_service_roads: bool = Field(default=True)


class SegmentOverridesPayload(BaseModel):
    """Optional explicit segment/junction include/exclude overrides."""

    include_link_ids: list[int] = Field(default_factory=list)
    exclude_link_ids: list[int] = Field(default_factory=list)
    include_junction_ids: list[int] = Field(default_factory=list)
    exclude_junction_ids: list[int] = Field(default_factory=list)


class TrafficSidePayload(str, Enum):
    """Driving side selection for a jurisdiction."""

    AUTO = "auto"
    LEFT = "left"
    RIGHT = "right"


class GeometryModePayload(str, Enum):
    """Geometry selection mode for SUMO network generation."""

    GEOJSON_EXACT = "geojson_exact"
    OSM_RADIUS = "osm_radius"


def _iter_geojson_positions(coords: object):
    if isinstance(coords, (list, tuple)):
        if (
            len(coords) >= 2
            and isinstance(coords[0], (int, float))
            and isinstance(coords[1], (int, float))
        ):
            yield float(coords[0]), float(coords[1])
            return
        for child in coords:
            yield from _iter_geojson_positions(child)


def _normalize_geometry_payload(
    *,
    geometry_geojson: dict | None,
    geometry_mode: GeometryModePayload | str | None,
) -> tuple[dict | None, str]:
    mode_raw = str(getattr(geometry_mode, "value", geometry_mode) or "").strip().lower()
    mode = mode_raw or GeometryModePayload.OSM_RADIUS.value
    if mode not in {
        GeometryModePayload.GEOJSON_EXACT.value,
        GeometryModePayload.OSM_RADIUS.value,
    }:
        raise ValueError("geometry_mode must be one of: geojson_exact, osm_radius")

    if geometry_geojson is None:
        if mode == GeometryModePayload.GEOJSON_EXACT.value:
            raise ValueError("geometry_geojson is required when geometry_mode=geojson_exact")
        return None, mode

    if not isinstance(geometry_geojson, dict):
        raise ValueError("geometry_geojson must be a JSON object")

    try:
        payload_bytes = len(json.dumps(geometry_geojson, ensure_ascii=False).encode("utf-8"))
    except Exception as exc:
        raise ValueError(f"geometry_geojson is not JSON-serializable: {exc}") from exc

    if payload_bytes > MAX_GEOMETRY_GEOJSON_BYTES:
        raise ValueError(
            f"geometry_geojson exceeds {MAX_GEOMETRY_GEOJSON_BYTES // (1024 * 1024)} MB limit"
        )

    geojson_type = str(geometry_geojson.get("type") or "")
    if geojson_type != "FeatureCollection":
        raise ValueError("geometry_geojson.type must be FeatureCollection")

    if "crs" in geometry_geojson:
        raise ValueError("geometry_geojson must be WGS84 GeoJSON (remove custom CRS metadata)")

    features = geometry_geojson.get("features")
    if not isinstance(features, list):
        raise ValueError("geometry_geojson.features must be an array")
    if len(features) > MAX_GEOMETRY_FEATURES:
        raise ValueError(f"geometry_geojson supports up to {MAX_GEOMETRY_FEATURES} features")

    for idx, feature in enumerate(features):
        if not isinstance(feature, dict):
            raise ValueError(f"geometry_geojson.features[{idx}] must be an object")
        geometry = feature.get("geometry")
        if not isinstance(geometry, dict):
            raise ValueError(f"geometry_geojson.features[{idx}].geometry is required")
        if not geometry.get("type"):
            raise ValueError(f"geometry_geojson.features[{idx}].geometry.type is required")
        if "coordinates" not in geometry:
            raise ValueError(f"geometry_geojson.features[{idx}].geometry.coordinates is required")

        for lon, lat in _iter_geojson_positions(geometry.get("coordinates")):
            if not (-180.0 <= lon <= 180.0) or not (-90.0 <= lat <= 90.0):
                raise ValueError(
                    f"geometry_geojson.features[{idx}] contains out-of-range WGS84 coordinates"
                )

    return geometry_geojson, mode


class AnalysisRequest(BaseModel):
    """Request model for creating an analysis job."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_m: int = Field(500, ge=50, le=1500)
    geometry_mode: GeometryModePayload = Field(
        default=GeometryModePayload.OSM_RADIUS,
        description="Geometry source for SUMO network generation.",
    )
    location_label: str | None = Field(
        default=None,
        description="Optional label for this selected location (e.g., J1).",
        max_length=64,
    )
    geometry_geojson: dict | None = Field(
        default=None,
        description="Optional authoritative GeoJSON FeatureCollection for exact geometry mode.",
    )
    proposed_improvement_link_id: int | None = None
    document_ids: list[UUID] | None = Field(
        default=None,
        description="Optional document UUIDs for data fusion",
    )
    notes_document_ids: list[UUID] | None = Field(
        default=None,
        description="Optional support document UUIDs attached via notes",
    )
    dataset_mode: str | None = Field(
        default="external",
        description="Data mode: external, observed, synthetic, or mixed",
    )
    road_type: str | None = Field(
        default=None,
        description="Road environment label (urban, highway, rural, junction)",
    )
    peak_timings: list[str] | None = Field(
        default=None,
        description="Peak timing labels",
    )
    peak_time_ranges: list[PeakTimeRange] | None = Field(
        default=None,
        description="Custom peak time ranges (HH:MM-HH:MM)",
    )
    future_growth_pct: int | None = Field(
        default=None,
        description="Projected growth percent per year",
    )
    state_code: str | None = Field(
        default=None,
        description="Two-letter state code for RTO vehicle mix (e.g., KA, MH)",
    )
    heavy_vehicle_split: dict[str, float] | None = Field(
        default=None,
        description="Optional bus/truck split for commercial + multi-axle traffic",
    )
    heavy_vehicle_policy: HeavyVehiclePolicy | None = Field(
        default=None,
        description="Optional heavy vehicle policy (night-only or peak-restricted truck share).",
    )
    sumo_tuning: SumoTuningPayload | None = Field(
        default=None,
        description="Optional SUMO per-scenario tuning overrides",
    )
    calibration_id: UUID | None = Field(
        default=None,
        description="Optional calibration UUID to apply video-derived SUMO tuning (async pipeline).",
    )
    road_class_filters: RoadClassFiltersPayload | None = Field(
        default=None,
        description="Optional road class filters for OSM extraction and preview",
    )
    segment_overrides: SegmentOverridesPayload | None = Field(
        default=None,
        description="Optional include/exclude link and junction overrides",
    )
    analysis_notes: str | None = Field(
        default=None,
        description="User-provided analysis context",
    )
    country: str | None = Field(
        default=None,
        description="Optional country name for jurisdiction-aware analysis (inferred if omitted).",
    )
    traffic_side: TrafficSidePayload = Field(
        default=TrafficSidePayload.AUTO,
        description="Driving side: auto (infer), left, or right.",
    )


class AnalysisCreateResponse(BaseModel):
    """Response for analysis creation."""

    job_id: str
    status: str
    created_at: str
    estimated_duration_sec: int


class AnalysisStatusResponse(BaseModel):
    """Response for analysis status."""

    job_id: str
    status: str
    created_at: str
    started_at: str | None
    completed_at: str | None
    current_stage: str | None
    progress_percent: int
    duration_sec: float | None
    report_url: str | None
    error_message: str | None


class ParadoxResponse(BaseModel):
    """Response model for paradox detection."""

    job_id: str
    link_id: int
    paradox_detected: bool
    improvement_factor: float
    message: str


class BatchPoint(BaseModel):
    """Single point payload for batch analysis."""

    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    radius_m: int = Field(500, ge=50, le=1500)
    geometry_mode: GeometryModePayload = Field(default=GeometryModePayload.OSM_RADIUS)
    location_label: str | None = Field(default=None, max_length=64)
    geometry_geojson: dict | None = None
    proposed_improvement_link_id: int | None = None
    document_ids: list[UUID] | None = None
    notes_document_ids: list[UUID] | None = None
    dataset_mode: str | None = Field(default="external")
    road_type: str | None = None
    peak_timings: list[str] | None = None
    peak_time_ranges: list[PeakTimeRange] | None = None
    future_growth_pct: int | None = None
    state_code: str | None = None
    heavy_vehicle_split: dict[str, float] | None = None
    heavy_vehicle_policy: HeavyVehiclePolicy | None = None
    sumo_tuning: SumoTuningPayload | None = None
    calibration_id: UUID | None = None
    road_class_filters: RoadClassFiltersPayload | None = None
    segment_overrides: SegmentOverridesPayload | None = None
    analysis_notes: str | None = None
    country: str | None = None
    traffic_side: TrafficSidePayload = TrafficSidePayload.AUTO


class SharedBatchOverridesPayload(BaseModel):
    """Shared optional payload applied to each batch point unless overridden."""

    document_ids: list[UUID] | None = None
    notes_document_ids: list[UUID] | None = None
    dataset_mode: str | None = Field(default="external")
    road_type: str | None = None
    peak_timings: list[str] | None = None
    peak_time_ranges: list[PeakTimeRange] | None = None
    future_growth_pct: int | None = None
    state_code: str | None = None
    heavy_vehicle_split: dict[str, float] | None = None
    heavy_vehicle_policy: HeavyVehiclePolicy | None = None
    sumo_tuning: SumoTuningPayload | None = None
    calibration_id: UUID | None = None
    road_class_filters: RoadClassFiltersPayload | None = None
    segment_overrides: SegmentOverridesPayload | None = None
    analysis_notes: str | None = None
    country: str | None = None
    traffic_side: TrafficSidePayload = TrafficSidePayload.AUTO


class BatchAnalysisRequest(BaseModel):
    """Batch analysis request."""

    points: list[BatchPoint] = Field(..., min_length=1, max_length=10)
    shared_overrides: SharedBatchOverridesPayload | None = None


class BatchAnalysisResponse(BaseModel):
    """Batch analysis response."""

    jobs: list[dict]
    count: int


def _build_extra_params(
    *,
    document_ids: list[UUID] | None = None,
    notes_document_ids: list[UUID] | None = None,
    dataset_mode: str | None = None,
    road_type: str | None = None,
    peak_timings: list[str] | None = None,
    peak_time_ranges: list[PeakTimeRange] | None = None,
    future_growth_pct: int | None = None,
    state_code: str | None = None,
    heavy_vehicle_split: dict[str, float] | None = None,
    heavy_vehicle_policy: HeavyVehiclePolicy | None = None,
    sumo_tuning: SumoTuningPayload | None = None,
    calibration_id: UUID | None = None,
    road_class_filters: RoadClassFiltersPayload | None = None,
    segment_overrides: SegmentOverridesPayload | None = None,
    analysis_notes: str | None = None,
    country: str | None = None,
    traffic_side: TrafficSidePayload | str | None = None,
    geometry_mode: GeometryModePayload | str | None = None,
    location_label: str | None = None,
    geometry_geojson: dict | None = None,
) -> dict[str, object]:
    extra_params: dict[str, object] = {}
    if document_ids:
        extra_params["document_ids"] = [str(doc_id) for doc_id in document_ids]
    if notes_document_ids:
        extra_params["notes_document_ids"] = [str(doc_id) for doc_id in notes_document_ids]
    if dataset_mode:
        extra_params["dataset_mode"] = dataset_mode
    if road_type:
        extra_params["road_type"] = road_type
    if peak_timings:
        extra_params["peak_timings"] = peak_timings
    if peak_time_ranges:
        extra_params["peak_time_ranges"] = [r.model_dump() for r in peak_time_ranges]
    if future_growth_pct is not None:
        extra_params["future_growth_pct"] = future_growth_pct
    if state_code:
        extra_params["state_code"] = state_code
    if heavy_vehicle_split:
        extra_params["heavy_vehicle_split"] = heavy_vehicle_split
    if heavy_vehicle_policy:
        extra_params["heavy_vehicle_policy"] = heavy_vehicle_policy.model_dump()
    if sumo_tuning:
        extra_params["sumo_tuning"] = sumo_tuning.model_dump()
    if calibration_id is not None:
        extra_params["calibration_id"] = str(calibration_id)
    if road_class_filters:
        extra_params["road_class_filters"] = road_class_filters.model_dump()
    if segment_overrides:
        extra_params["segment_overrides"] = segment_overrides.model_dump()
    if analysis_notes:
        extra_params["analysis_notes"] = analysis_notes
    if country:
        extra_params["country"] = country
    if traffic_side:
        # Ensure JSON-serializable value for persistence.
        extra_params["traffic_side"] = str(getattr(traffic_side, "value", traffic_side))
    if location_label:
        extra_params["location_label"] = location_label.strip()[:64]
    if geometry_mode is not None or geometry_geojson is not None:
        normalized_geojson, normalized_mode = _normalize_geometry_payload(
            geometry_geojson=geometry_geojson,
            geometry_mode=geometry_mode,
        )
        extra_params["geometry_mode"] = normalized_mode
        if normalized_geojson is not None:
            extra_params["geometry_geojson"] = normalized_geojson
    return extra_params


@router.get("/test")
async def test_endpoint():
    """Simple test endpoint to verify router is working."""
    return {"message": "Analysis router is working"}


class AnalysisListItem(BaseModel):
    """Response model for list items."""

    job_id: str
    status: str
    created_at: str


class AnalysisListResponse(BaseModel):
    """Response model for job listings."""

    jobs: list[AnalysisListItem]
    total_count: int


@router.get("", response_model=AnalysisListResponse)
@router.get("/", response_model=AnalysisListResponse, include_in_schema=False)
async def list_analyses(
    status: str | None = None,
    limit: int = 20,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
):
    """List analysis jobs with optional status filter."""
    service = AnalysisService(db)
    jobs = await service.list_jobs(status, limit, offset)
    return {
        "jobs": [
            AnalysisListItem(
                job_id=str(job.id),
                status=job.status,
                created_at=job.created_at.isoformat() if job.created_at else datetime.now(timezone.utc).isoformat(),
            )
            for job in jobs
        ],
        "total_count": len(jobs),
    }


@router.post("", response_model=AnalysisCreateResponse, status_code=status.HTTP_202_ACCEPTED)
@router.post("/", response_model=AnalysisCreateResponse, status_code=status.HTTP_202_ACCEPTED, include_in_schema=False)
async def create_analysis(
    request: AnalysisRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new traffic corridor analysis job.
    """
    service = AnalysisService(db)
    try:
        settings = get_settings()
        if (
            not settings.enable_geojson_exact_sumo
            and request.geometry_mode == GeometryModePayload.GEOJSON_EXACT
        ):
            raise HTTPException(status_code=422, detail="geojson_exact mode is disabled")
        extra_params = _build_extra_params(
            document_ids=request.document_ids,
            notes_document_ids=request.notes_document_ids,
            dataset_mode=request.dataset_mode,
            road_type=request.road_type,
            peak_timings=request.peak_timings,
            peak_time_ranges=request.peak_time_ranges,
            future_growth_pct=request.future_growth_pct,
            state_code=request.state_code,
            heavy_vehicle_split=request.heavy_vehicle_split,
            heavy_vehicle_policy=request.heavy_vehicle_policy,
            sumo_tuning=request.sumo_tuning,
            calibration_id=request.calibration_id,
            road_class_filters=request.road_class_filters,
            segment_overrides=request.segment_overrides,
            analysis_notes=request.analysis_notes,
            geometry_mode=request.geometry_mode,
            location_label=request.location_label,
            geometry_geojson=request.geometry_geojson,
        )
        country, side = await _resolve_country_and_traffic_side(
            lat=request.lat,
            lon=request.lon,
            requested_country=request.country,
            requested_side=request.traffic_side,
        )
        extra_params.update({"country": country, "traffic_side": side.value})

        job = await service.create_job(
            lat=request.lat,
            lon=request.lon,
            radius_m=request.radius_m,
            proposed_improvement_link_id=request.proposed_improvement_link_id,
            extra_params=extra_params or None,
        )
        # Prefer worker queue (Redis) so heavy orchestration never blocks the API process.
        try:
            queue = JobQueue()
            await queue.connect()
            await queue.enqueue(str(job.id))
            await queue.close()
        except Exception as exc:
            logger.warning(f"Job queue enqueue failed; falling back to BackgroundTasks: {exc}")
            background_tasks.add_task(_run_orchestrator, job.id)
        created_at = job.created_at.isoformat() if getattr(job, "created_at", None) else datetime.now(timezone.utc).isoformat()
        return {
            "job_id": str(job.id),
            "status": job.status,
            "created_at": created_at,
            "estimated_duration_sec": 155,
        }
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise exc
        if isinstance(exc, ValueError):
            raise HTTPException(status_code=422, detail=str(exc))
        logger.error(f"Failed to create analysis job: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create analysis job")


@router.post("/batch", response_model=BatchAnalysisResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis_batch(
    request: BatchAnalysisRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Create multiple analysis jobs in a single request."""
    jobs = []

    service = AnalysisService(db)
    shared = request.shared_overrides
    try:
        settings = get_settings()
        for idx, point in enumerate(request.points):
            if (
                not settings.enable_geojson_exact_sumo
                and point.geometry_mode == GeometryModePayload.GEOJSON_EXACT
            ):
                raise HTTPException(status_code=422, detail="geojson_exact mode is disabled")
            shared_params = _build_extra_params(
                document_ids=shared.document_ids if shared else None,
                notes_document_ids=shared.notes_document_ids if shared else None,
                dataset_mode=shared.dataset_mode if shared else None,
                road_type=shared.road_type if shared else None,
                peak_timings=shared.peak_timings if shared else None,
                peak_time_ranges=shared.peak_time_ranges if shared else None,
                future_growth_pct=shared.future_growth_pct if shared else None,
                state_code=shared.state_code if shared else None,
                heavy_vehicle_split=shared.heavy_vehicle_split if shared else None,
                heavy_vehicle_policy=shared.heavy_vehicle_policy if shared else None,
                sumo_tuning=shared.sumo_tuning if shared else None,
                calibration_id=shared.calibration_id if shared else None,
                road_class_filters=shared.road_class_filters if shared else None,
                segment_overrides=shared.segment_overrides if shared else None,
                analysis_notes=shared.analysis_notes if shared else None,
            )
            point_params = _build_extra_params(
                document_ids=point.document_ids,
                notes_document_ids=point.notes_document_ids,
                dataset_mode=point.dataset_mode if "dataset_mode" in point.model_fields_set else None,
                road_type=point.road_type,
                peak_timings=point.peak_timings,
                peak_time_ranges=point.peak_time_ranges,
                future_growth_pct=point.future_growth_pct,
                state_code=point.state_code,
                heavy_vehicle_split=point.heavy_vehicle_split,
                heavy_vehicle_policy=point.heavy_vehicle_policy,
                sumo_tuning=point.sumo_tuning,
                calibration_id=point.calibration_id,
                road_class_filters=point.road_class_filters,
                segment_overrides=point.segment_overrides,
                analysis_notes=point.analysis_notes,
                geometry_mode=point.geometry_mode,
                location_label=point.location_label or f"J{idx + 1}",
                geometry_geojson=point.geometry_geojson,
            )
            requested_country = point.country or (shared.country if shared else None)
            requested_side: TrafficSidePayload | None = None
            if point.traffic_side and point.traffic_side != TrafficSidePayload.AUTO:
                requested_side = point.traffic_side
            elif shared and shared.traffic_side and shared.traffic_side != TrafficSidePayload.AUTO:
                requested_side = shared.traffic_side
            else:
                requested_side = TrafficSidePayload.AUTO

            country, side = await _resolve_country_and_traffic_side(
                lat=point.lat,
                lon=point.lon,
                requested_country=requested_country,
                requested_side=requested_side,
            )

            extra_params = {**shared_params, **point_params, "country": country, "traffic_side": side.value}

            job = await service.create_job(
                lat=point.lat,
                lon=point.lon,
                radius_m=point.radius_m,
                proposed_improvement_link_id=point.proposed_improvement_link_id,
                extra_params=extra_params or None,
            )

            try:
                queue = JobQueue()
                await queue.connect()
                await queue.enqueue(str(job.id))
                await queue.close()
            except Exception as exc:
                logger.warning(f"Job queue enqueue failed; falling back to BackgroundTasks: {exc}")
                background_tasks.add_task(_run_orchestrator, job.id)
            created_at = job.created_at.isoformat() if getattr(job, "created_at", None) else datetime.now(timezone.utc).isoformat()
            jobs.append({
                "job_id": str(job.id),
                "status": job.status,
                "created_at": created_at,
                "point_index": idx,
                "location_label": point.location_label or f"J{idx + 1}",
            })
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    return {"jobs": jobs, "count": len(jobs)}


async def _run_orchestrator(job_id: UUID) -> None:
    """Run the agent pipeline in the background."""
    async with async_session_maker() as session:
        cache = CacheService()
        await cache.connect()
        try:
            await run_analysis(job_id, session=session, cache=cache)
        finally:
            await cache.close()


@router.get("/{job_id}", response_model=AnalysisStatusResponse)
async def get_analysis_status(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get the status of an analysis job."""
    service = AnalysisService(db)
    job = await service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    # Best-effort stage/progress from latest thought (for UI progress bars).
    current_stage = None
    progress_percent_from_stage = None
    try:
        from sqlalchemy import select
        from app.infrastructure.database.models.reports import AgentThought
        from app.agent.stages import Stage

        thought_result = await db.execute(
            select(AgentThought)
            .where(AgentThought.job_id == job_id)
            .order_by(AgentThought.step_number.desc())
            .limit(1)
        )
        latest_thought = thought_result.scalar_one_or_none()
        if latest_thought and latest_thought.stage:
            stage_obj = Stage.from_string(latest_thought.stage)
            if stage_obj:
                current_stage = stage_obj.display_name
                progress_percent_from_stage = Stage.progress_percent(stage_obj)
    except Exception:
        current_stage = None
        progress_percent_from_stage = None

    progress_map = {
        "pending": 0,
        "running": 50,
        "completed": 100,
        "failed": 0,
    }
    duration = None
    if job.started_at and job.completed_at:
        duration = (job.completed_at - job.started_at).total_seconds()

    report_url = None
    try:
        if job.status == "completed":
            from app.application.services.report_storage import ReportStorage

            storage = ReportStorage()
            pdf_path = await storage.get_report_path(job.id)
            if pdf_path:
                report_url = storage.get_public_url(job.id)
    except Exception:
        report_url = None

    return {
        "job_id": str(job.id),
        "status": job.status,
        "created_at": job.created_at.isoformat() if job.created_at else datetime.now(timezone.utc).isoformat(),
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "current_stage": current_stage,
        "progress_percent": progress_percent_from_stage if progress_percent_from_stage is not None else progress_map.get(job.status, 0),
        "duration_sec": duration,
        "report_url": report_url,
        "error_message": job.error_message,
    }


@router.get("/{job_id}/geojson")
async def get_analysis_geojson(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Get GeoJSON data for an analysis job."""
    service = AnalysisService(db)
    try:
        geojson = await service.get_corridor_geojson(job_id)
        if not geojson:
            raise HTTPException(status_code=404, detail="Corridor data not found for this job")
        return geojson
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/paradox/{job_id}/{link_id}", response_model=ParadoxResponse)
async def detect_braess_paradox(
    job_id: UUID,
    link_id: int,
    capacity_increase: float = 1.5,
    db: AsyncSession = Depends(get_db),
):
    """Detect Braess's paradox for a specific link."""
    service = AnalysisService(db)
    try:
        result = await service.detect_braess_paradox(
            job_id=job_id,
            link_id=link_id,
            capacity_increase=capacity_increase,
        )
        paradox_detected = bool(result.paradox_risk and result.paradox_risk > 0.5)
        return {
            "job_id": str(job_id),
            "link_id": link_id,
            "paradox_detected": paradox_detected,
            "improvement_factor": capacity_increase,
            "message": "High risk of Braess's Paradox" if paradox_detected else "No Braess paradox detected",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_analysis(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Cancel an analysis job."""
    service = AnalysisService(db)
    job = await service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    job.fail("Cancelled by user")
    await db.commit()
    return None
