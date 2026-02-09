"""
AXIOM Urban V2.0 - Results Endpoints

Retrieve completed analysis results.
"""

from pathlib import Path
from typing import Any
from uuid import UUID
from urllib.parse import unquote

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.dxf_generator import (
    build_dxf_from_primitives,
    LAYER_PAVEMENT,
)
from app.application.services.consolidated_report_service import ConsolidatedReportService
from app.infrastructure.database.session import get_db
from app.core.config import get_settings
from app.core.exceptions import AnalysisNotFoundError, ResultsNotReadyError, ErrorResponse
from app.core.logging import get_logger
from app.infrastructure.database.models.corridors import Corridor, CorridorLink, CorridorJunction
from app.infrastructure.database.models.jobs import AnalysisJob
from app.infrastructure.database.models.physics import PhysicsResult
from app.infrastructure.database.models.reports import ConsolidatedReport, GeneratedReport
from app.application.services.geometry.network_svg import collect_junction_polylines
from app.application.services.geometry.ddi_generator import DDIGenerator
from app.application.services.geometry.roundabout_generator import RoundaboutGenerator
from app.application.services.geometry.signal_generator import SignalDiagramGenerator
from app.application.services.geometry.turbo_generator import TurboRoundaboutGenerator
from app.application.services.geometry.spui_generator import SPUIGenerator
from app.application.services.geometry.cfi_generator import CFIGenerator
from app.application.services.geometry.mut_generator import MUTGenerator
from app.application.services.geometry.rcut_generator import RCUTGenerator
from app.application.schemas.results import (
    AnalysisResultsResponse,
    BraessAnalysis,
    CriticalLink,
    Recommendation,
)
from app.application.services.report_storage import ReportStorage
from app.application.services.report_data import ReportDataBuilder

logger = get_logger(__name__)
router = APIRouter(tags=["results"])


class ConsolidatedPointPayload(BaseModel):
    job_id: UUID
    location_label: str | None = Field(default=None, max_length=64)


class ConsolidatedReportRequest(BaseModel):
    points: list[ConsolidatedPointPayload] = Field(..., min_length=1, max_length=10)
    include_annexes: bool = True


class ConsolidatedReportResponse(BaseModel):
    report_id: str
    pdf_url: str
    point_count: int
    summary: str


@router.get(
    "/{job_id}/dxf/{drawing_key}",
    responses={
        200: {"content": {"application/dxf": {}}},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def download_dxf(
    job_id: UUID,
    drawing_key: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """
    Export a DXF drawing for a stored drawing key.

    Keys come from GeneratedReport.geometry_svgs and follow conventions:
      - J{id}_existing_osm
      - J{id}_{design_slug}
    """
    key = unquote(drawing_key or "").strip()
    if not key:
        raise HTTPException(status_code=400, detail="drawing_key is required")

    report = await db.scalar(select(GeneratedReport).where(GeneratedReport.job_id == job_id))
    geometry_svgs = report.geometry_svgs if report and isinstance(report.geometry_svgs, dict) else None
    if not geometry_svgs or key not in geometry_svgs:
        raise HTTPException(status_code=404, detail="Drawing key not found for this job")

    # OSM plan-view DXF: regenerate from corridor links for true meter-scale geometry.
    if key.endswith("_existing_osm"):
        import re

        m = re.match(r"^J(?P<jid>\\d+)_existing_osm$", key)
        if not m:
            raise HTTPException(status_code=400, detail="Invalid existing OSM drawing key format")
        junction_id = int(m.group("jid"))

        corridor = await db.scalar(select(Corridor).where(Corridor.job_id == job_id))
        if not corridor:
            raise HTTPException(status_code=409, detail="Corridor not available for this job")

        junction = await db.scalar(
            select(CorridorJunction).where(
                CorridorJunction.corridor_id == corridor.id,
                CorridorJunction.id == junction_id,
            )
        )
        if not junction:
            raise HTTPException(status_code=404, detail="Junction not found")

        links = (await db.scalars(select(CorridorLink).where(CorridorLink.corridor_id == corridor.id))).all()
        # Mirror the geometry tool's view radius heuristic.
        job = await db.get(AnalysisJob, job_id)
        params = job.input_params if job and isinstance(job.input_params, dict) else {}
        report_radius_m = float(params.get("radius_m") or 2500.0)
        view_radius_m = float(min(350.0, max(150.0, report_radius_m / 10.0)))

        collected = collect_junction_polylines(junction=junction, links=links, radius_m=view_radius_m)
        if not collected:
            raise HTTPException(status_code=409, detail="Unable to generate OSM plan-view geometry for this junction")
        lines_xy, _center_lat, _center_lon = collected
        primitives = [
            {"type": "polyline", "layer": LAYER_PAVEMENT, "closed": False, "points": line}
            for line in lines_xy
            if isinstance(line, list) and len(line) >= 2
        ]
        dxf_bytes = build_dxf_from_primitives(primitives)
    else:
        # Parametric plan-view DXF: regenerate primitives from the parametric generator.
        design_slug = key.split("_")[-1].strip().lower()
        traffic_side = "left"
        job = await db.get(AnalysisJob, job_id)
        params = job.input_params if job and isinstance(job.input_params, dict) else {}
        ts = str(params.get("traffic_side") or "").strip().lower()
        if ts in {"left", "right"}:
            traffic_side = ts

        primitives: list[dict[str, Any]] = []
        if design_slug == "ddi":
            result = DDIGenerator().generate(include_dimensions=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug == "turbo":
            result = TurboRoundaboutGenerator().generate(include_dimensions=True, traffic_side=traffic_side, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug == "signal":
            result = SignalDiagramGenerator().generate(show_intersection_view=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug == "roundabout":
            result = RoundaboutGenerator().generate(traffic_side=traffic_side, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug == "spui":
            result = SPUIGenerator().generate(include_dimensions=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug in ("cfi", "dlt"):
            result = CFIGenerator().generate(include_dimensions=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug in ("mut", "michigan_left"):
            result = MUTGenerator().generate(include_dimensions=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        elif design_slug in ("rcut", "j_turn", "superstreet"):
            result = RCUTGenerator().generate(include_dimensions=True, record_primitives=True)
            primitives = list((result.metadata or {}).get("primitives") or [])
        else:
            raise HTTPException(status_code=400, detail=f"DXF export not supported for design '{design_slug}'")

        if not primitives:
            raise HTTPException(status_code=409, detail="No primitives available to export for this drawing")
        dxf_bytes = build_dxf_from_primitives(primitives)

    filename = f"{str(job_id)}_{key}.dxf".replace("/", "_").replace("\\", "_")
    return Response(
        content=dxf_bytes,
        media_type="application/dxf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/consolidated",
    response_model=ConsolidatedReportResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_consolidated_report(
    request: ConsolidatedReportRequest,
    db: AsyncSession = Depends(get_db),
):
    """Build a master+annex consolidated PDF across multiple completed jobs."""
    if not get_settings().enable_consolidated_pdf:
        raise HTTPException(status_code=404, detail="Consolidated reporting is disabled")
    service = ConsolidatedReportService(db)
    try:
        result = await service.build(
            points=[
                {"job_id": point.job_id, "location_label": point.location_label}
                for point in request.points
            ],
            include_annexes=request.include_annexes,
        )
        return ConsolidatedReportResponse(**result)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        logger.error(f"Failed to generate consolidated report: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate consolidated report")


@router.get("/consolidated/{report_id}", response_model=ConsolidatedReportResponse)
async def get_consolidated_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """Fetch metadata for a previously generated consolidated PDF."""
    if not get_settings().enable_consolidated_pdf:
        raise HTTPException(status_code=404, detail="Consolidated reporting is disabled")
    report = await db.get(ConsolidatedReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail=f"Consolidated report {report_id} not found")

    pdf_name = Path(report.pdf_path).name if report.pdf_path else f"consolidated_{report_id}.pdf"
    return ConsolidatedReportResponse(
        report_id=str(report.id),
        pdf_url=f"/static/reports/{pdf_name}",
        point_count=len(report.job_ids_json or []),
        summary=report.summary or "",
    )


@router.get(
    "/{job_id}",
    response_model=AnalysisResultsResponse,
    summary="Get analysis results",
    description="""
    Get the complete results of a finished analysis job.
    
    **Returns all analysis outputs including:**
    - Executive summary text
    - Critical links with GeoJSON geometry for map display
    - Braess's paradox analysis (if applicable)
    - IRC compliance recommendations
    - Junction redesign SVG diagrams
    - PDF report download URL
    - Overall compliance score (0-100)
    
    **Note:** Results are only available after job status is "completed".
    Poll the status endpoint or use WebSocket for real-time completion notification.
    """,
    responses={
        200: {
            "description": "Analysis results retrieved successfully"
        },
        404: {
            "description": "Job not found or not yet completed",
            "model": ErrorResponse
        }
    }
)
async def get_results(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Get the complete results of a finished analysis job.
    """
    # Get the job
    job = await db.get(AnalysisJob, job_id)
    
    if not job:
        raise AnalysisNotFoundError(str(job_id))
    
    # Check if job is completed
    if job.status != "completed":
        raise ResultsNotReadyError(str(job_id), job.status)
    
    # Get the generated report
    report_result = await db.execute(
        select(GeneratedReport).where(GeneratedReport.job_id == job_id)
    )
    report = report_result.scalar_one_or_none()
    
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No report found for job {job_id}",
        )
    
    # Get corridor data
    corridor_result = await db.execute(
        select(Corridor).where(Corridor.job_id == job_id)
    )
    corridor = corridor_result.scalar_one_or_none()
    
    # Get critical links
    critical_links = await _get_critical_links(db, job_id, corridor)
    
    # Get Braess analysis
    braess_analysis = await _get_braess_analysis(db, job_id)
    
    # Build recommendations from report data
    recommendations = _build_recommendations(report)
    
    # Get PDF URL
    storage = ReportStorage()
    pdf_url = storage.get_public_url(job_id)
    
    # Build summary
    summary = report.summary_markdown or _generate_default_summary(
        job, corridor, critical_links, report
    )

    try:
        report_data = await ReportDataBuilder(db).build(job_id)
    except Exception as exc:
        logger.warning(f"Report data build failed for job {job_id}: {exc}")
        report_data = {}
    
    logger.info(
        f"Results retrieved for job {job_id}",
        extra={
            "job_id": str(job_id),
            "compliance_score": report.compliance_score,
            "critical_links": len(critical_links),
        },
    )
    
    return AnalysisResultsResponse(
        job_id=job_id,
        summary=summary,
        compliance_score=report.compliance_score,
        critical_links=critical_links,
        braess_analysis=braess_analysis,
        recommendations=recommendations,
        geometry_svgs=report.geometry_svgs or {},
        pdf_url=pdf_url,
        report_data=report_data,
        created_at=report.created_at,
    )


async def _get_critical_links(
    db: AsyncSession,
    job_id: UUID,
    corridor: Corridor | None,
) -> list[CriticalLink]:
    """Get critical links with GeoJSON geometry."""
    
    if not corridor:
        return []
    
    # Get physics results for critical links
    physics_result = await db.execute(
        select(PhysicsResult)
        .where(PhysicsResult.job_id == job_id)
        .where(PhysicsResult.wave_speed < -15)  # Critical threshold
        .order_by(PhysicsResult.wave_speed)
        .limit(10)
    )
    physics_data = physics_result.scalars().all()
    
    if not physics_data:
        return []
    
    # Get the link data
    link_ids = [p.link_id for p in physics_data]
    link_result = await db.execute(
        select(CorridorLink).where(CorridorLink.id.in_(link_ids))
    )
    links = {l.id: l for l in link_result.scalars().all()}
    
    critical_links = []
    for pr in physics_data:
        link = links.get(pr.link_id)
        if not link:
            continue
        
        # Build GeoJSON from link path
        geojson = _build_geojson(link)
        
        critical_links.append(CriticalLink(
            link_id=pr.link_id,
            highway_type=link.highway_type or "unknown",
            shockwave_speed=pr.wave_speed or -20.0,
            cascade_time_min=abs(pr.wave_speed or -20.0) / 10,
            geojson=geojson,
        ))
    
    return critical_links


def _build_geojson(link: CorridorLink) -> dict:
    """Build GeoJSON LineString from corridor link."""
    # Default GeoJSON structure
    geojson = {
        "type": "LineString",
        "coordinates": [],
    }
    
    try:
        # Try to extract coordinates from path (WKB or WKT)
        if hasattr(link, 'path') and link.path:
            from shapely import wkb
            from geoalchemy2.shape import to_shape
            
            # Convert from PostGIS geography to Shapely
            shape = to_shape(link.path)
            if shape:
                coords = list(shape.coords)
                geojson["coordinates"] = [[c[0], c[1]] for c in coords]
    except Exception as e:
        logger.warning(f"Could not build GeoJSON for link {link.id}: {e}")
        # Return null coordinates rather than fabricated placeholder values
        geojson["coordinates"] = None
    
    return geojson


async def _get_braess_analysis(
    db: AsyncSession,
    job_id: UUID,
) -> BraessAnalysis | None:
    """Get Braess's paradox analysis results."""
    
    # Get physics result with paradox data
    result = await db.execute(
        select(PhysicsResult)
        .where(PhysicsResult.job_id == job_id)
        .where(PhysicsResult.paradox_risk.isnot(None))
        .order_by(PhysicsResult.paradox_risk.desc())
        .limit(1)
    )
    pr = result.scalar_one_or_none()
    
    if not pr or pr.paradox_risk is None:
        return None
    paradox_risk = float(pr.paradox_risk)
    
    # Determine recommendation
    if paradox_risk > 0.7:
        recommendation = "ABORT"
    elif paradox_risk > 0.4:
        recommendation = "CAUTION"
    else:
        recommendation = "PROCEED"
    
    # Estimate system cost delta
    system_cost_delta_pct = (paradox_risk - 0.5) * 20
    
    return BraessAnalysis(
        improvement_link_id=pr.link_id,
        paradox_risk=paradox_risk,
        system_cost_delta_pct=system_cost_delta_pct,
        recommendation=recommendation,
    )


def _build_recommendations(report: GeneratedReport) -> list[Recommendation]:
    """Build recommendation objects from report data."""
    
    if not report.recommendations:
        return []
    
    recommendations = []
    for rec in report.recommendations:
        try:
            recommendations.append(Recommendation(
                type=rec.get("category", "general").lower().replace(":", "").replace(" ", "_"),
                severity=rec.get("priority", "medium"),
                description=rec.get("action", rec.get("issue", "No description")),
                irc_clause=rec.get("rule"),
            ))
        except Exception as e:
            logger.warning(f"Error parsing recommendation: {e}")
    
    return recommendations


def _generate_default_summary(
    job: AnalysisJob,
    corridor: Corridor | None,
    critical_links: list[CriticalLink],
    report: GeneratedReport,
) -> str:
    """Generate a default summary if none exists."""
    
    params = job.input_params or {}
    lat = params.get("lat", 0)
    lon = params.get("lon", 0)
    radius = params.get("radius_m", 2500)
    
    parts = [
        f"Traffic corridor analysis completed for coordinates ({lat:.4f}, {lon:.4f}) "
        f"within a {radius}m radius."
    ]
    
    if corridor:
        parts.append(
            f"The network comprises {corridor.node_count} junctions and "
            f"{corridor.edge_count} road links."
        )
    
    if critical_links:
        parts.append(
            f"{len(critical_links)} critical bottleneck(s) identified with significant "
            f"upstream queue propagation."
        )
    
    parts.append(
        f"Overall compliance score: {report.compliance_score}/100."
    )
    
    return " ".join(parts)


@router.get("/{job_id}/pdf")
async def get_pdf_info(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Get PDF report information for a job.
    
    Returns URL and metadata about the PDF report.
    """
    # Get the job
    job = await db.get(AnalysisJob, job_id)
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Analysis job {job_id} not found",
        )
    
    # Get report
    report_result = await db.execute(
        select(GeneratedReport).where(GeneratedReport.job_id == job_id)
    )
    report = report_result.scalar_one_or_none()
    
    if not report or not report.pdf_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No PDF report found for job {job_id}",
        )
    
    storage = ReportStorage()
    
    return {
        "job_id": str(job_id),
        "pdf_url": storage.get_public_url(job_id),
        "file_size_kb": report.file_size_kb,
        "created_at": report.created_at.isoformat(),
    }


@router.get("/{job_id}/svg/{svg_key}")
async def download_geometry_svg(
    job_id: UUID,
    svg_key: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Download a geometry SVG artifact by key for a completed job.
    """
    job = await db.get(AnalysisJob, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Analysis job {job_id} not found")

    report_result = await db.execute(select(GeneratedReport).where(GeneratedReport.job_id == job_id))
    report = report_result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No report found for job {job_id}")

    geometry_svgs = report.geometry_svgs if isinstance(report.geometry_svgs, dict) else {}
    key = unquote(svg_key)
    svg_content = geometry_svgs.get(key)
    if not isinstance(svg_content, str) or not svg_content.strip():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"SVG '{key}' not found")

    filename = f"{job_id}_{key}.svg".replace(" ", "_")
    return Response(
        content=svg_content,
        media_type="image/svg+xml",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
