"""
AXIOM Urban V2.0 - OSM Fetch Agent Tool

Agent tool for fetching and persisting OpenStreetMap road network data.
This tool is called by the Gemini agent during the OSM_FETCH stage.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.cache.redis import CacheService
from app.infrastructure.external.osm_client import OSMClient, OverpassError
from app.application.services.osm_service import OSMService
from app.application.services.corridor_service import CorridorService

logger = logging.getLogger(__name__)


@dataclass
class FetchOSMResult:
    """Result of OSM fetch operation."""
    success: bool
    corridor_id: Optional[UUID]
    node_count: int
    edge_count: int
    junction_count: int
    total_length_km: float
    signal_count: int
    institution_count: int
    cached: bool
    fetch_time_ms: int
    error: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "corridor_id": str(self.corridor_id) if self.corridor_id else None,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "junction_count": self.junction_count,
            "total_length_km": self.total_length_km,
            "signal_count": self.signal_count,
            "institution_count": self.institution_count,
            "cached": self.cached,
            "fetch_time_ms": self.fetch_time_ms,
            "error": self.error,
        }


class FetchOSMTopologyTool:
    """
    Agent tool for fetching OSM road network topology.
    
    This tool uses the OSMService to:
    1. Fetch road network from Overpass
    2. Build network graph
    3. Persist to database
    
    Usage by agent:
        result = await tool.execute(
            job_id="uuid",
            lat=12.9172,
            lon=77.6412,
            radius_m=2500
        )
    """
    
    # Tool metadata for Gemini function calling
    TOOL_NAME = "fetch_osm_topology"
    TOOL_DESCRIPTION = (
        "Fetches road network topology from OpenStreetMap for the specified location. "
        "Returns corridor metadata including node/edge counts, junctions, and traffic signals."
    )
    TOOL_SCHEMA = {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "lat": {
                "type": "number",
                "description": "Center latitude (WGS84)",
                "minimum": -90,
                "maximum": 90,
            },
            "lon": {
                "type": "number",
                "description": "Center longitude (WGS84)",
                "minimum": -180,
                "maximum": 180,
            },
            "radius_m": {
                "type": "integer",
                "description": "Search radius in meters",
                "minimum": 50,
                "maximum": 1500,
            },
            "document_ids": {
                "type": "array",
                "description": "Optional document UUIDs to fuse with OSM data",
                "items": {"type": "string"},
            },
            "dataset_mode": {
                "type": "string",
                "description": "Dataset mode: synthetic, observed, external, or mixed",
            },
            "road_type": {
                "type": "string",
                "description": "Road environment filter: urban, highway, rural, junction",
            },
        },
        "required": ["job_id", "lat", "lon", "radius_m"],
    }
    
    def __init__(
        self,
        session: AsyncSession,
        cache: CacheService,
        osm_client: OSMClient | None = None,
    ):
        self.session = session
        self.cache = cache
        self.osm_service = OSMService(session, cache, osm_client)
        self.corridor_service = CorridorService(session)
        # Ensure tool-level corridor service is used for persistence (test patching)
        self.osm_service.corridor_service = self.corridor_service
    
    async def execute(
        self,
        job_id: str,
        lat: float,
        lon: float,
        radius_m: int,
        document_ids: Optional[list[str]] = None,
        dataset_mode: Optional[str] = None,
        road_type: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Execute the OSM fetch operation.
        
        Args:
            job_id: Analysis job UUID string
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius in meters
        
        Returns:
            Dictionary with fetch results
        """
        start_time = time.monotonic()
        
        try:
            job_uuid = uuid.UUID(job_id)
        except ValueError:
            return {
                "success": False,
                "error": f"Invalid job_id: {job_id}",
                "fetch_time_ms": 0,
            }
        
        try:
            result = await self.osm_service.fetch_corridor_network(
                job_id=job_uuid,
                lat=lat,
                lon=lon,
                radius_m=radius_m,
                road_type=road_type,
            )

            if document_ids:
                from app.application.services.fusion_service import FusionService

                fusion_service = FusionService(self.session)
                try:
                    fusion_result = await fusion_service.fuse_data(
                        corridor_id=uuid.UUID(result["corridor_id"]),
                        document_ids=[uuid.UUID(doc_id) for doc_id in document_ids],
                    )
                    result["fusion"] = fusion_result
                except Exception as e:
                    logger.warning(f"Data fusion failed: {e}")
                    result["fusion"] = {
                        "success": False,
                        "message": f"Fusion failed: {e}",
                    }

            # Optional external data enrichment
            try:
                from app.core.config import get_settings
                from app.infrastructure.database.models.jobs import AnalysisJob
                from app.application.services.external.market_data import ExternalMarketDataService

                settings = get_settings()
                if settings.external_data_enabled:
                    job = await self.session.get(AnalysisJob, job_uuid)
                    params = job.input_params if job else {}
                    if not isinstance(params, dict):
                        params = {}
                    mode_value = dataset_mode or params.get("dataset_mode") or ""
                    if not isinstance(mode_value, str):
                        mode_value = str(mode_value)
                    mode = mode_value.lower()
                    if mode in {"external", "mixed"}:
                        service = ExternalMarketDataService(self.session)
                        external_snapshot = await service.collect_and_persist(
                            job_id=str(job_uuid),
                            lat=lat,
                            lon=lon,
                            radius_m=radius_m,
                        )
                        result["external_data"] = external_snapshot
            except Exception as e:
                logger.warning(f"External data enrichment failed: {e}")

            # Mapbox enrichment: auto-fill road attributes, POIs, isochrones,
            # and congestion profile.  User-provided values are never overridden.
            try:
                from app.application.services.external.mapbox_enrichment import MapboxEnrichmentService
                from app.infrastructure.database.models.jobs import AnalysisJob
                from app.infrastructure.database.models.corridors import CorridorLink

                enrichment_svc = MapboxEnrichmentService()
                if enrichment_svc.is_available:
                    enrichment = await enrichment_svc.enrich(
                        lat=lat, lon=lon, radius_m=radius_m,
                    )
                    result["mapbox_enrichment"] = enrichment.to_dict()

                    # Auto-fill corridor link attributes from Mapbox road data
                    # when the user has NOT explicitly provided them.
                    job = await self.session.get(AnalysisJob, job_uuid)
                    user_params = (job.input_params if job else {}) or {}
                    corridor_id_str = result.get("corridor_id")
                    if corridor_id_str and enrichment.road_attributes:
                        from sqlalchemy import select
                        links_result = await self.session.execute(
                            select(CorridorLink).where(
                                CorridorLink.corridor_id == uuid.UUID(corridor_id_str)
                            )
                        )
                        links = links_result.scalars().all()

                        # Build best-guess road attributes from Mapbox
                        lane_counts = [ra.lane_count for ra in enrichment.road_attributes if ra.lane_count]
                        speed_limits = [ra.speed_limit_kph for ra in enrichment.road_attributes if ra.speed_limit_kph]
                        best_lanes = int(sum(lane_counts) / len(lane_counts)) if lane_counts else None
                        best_speed = int(sum(speed_limits) / len(speed_limits)) if speed_limits else None

                        for link in links:
                            changed = False
                            # Only fill if not already set and user didn't override
                            if best_lanes and not link.lane_count:
                                link.lane_count = best_lanes
                                changed = True
                            if best_speed and not link.free_flow_speed:
                                link.free_flow_speed = best_speed / 3.6  # store as m/s
                                changed = True
                            if changed:
                                self.session.add(link)

                        await self.session.flush()

                    # Persist enrichment data to job params
                    if job:
                        params = dict(job.input_params or {})
                        params["mapbox_enrichment"] = enrichment.to_dict()
                        # Auto-fill POI-based pedestrian volume estimate
                        if enrichment.poi_summary.estimated_pedestrian_volume_pph > 0:
                            params.setdefault(
                                "estimated_ped_volume_pph",
                                enrichment.poi_summary.estimated_pedestrian_volume_pph,
                            )
                        job.input_params = params
                        await self.session.commit()
            except Exception as e:
                logger.warning(f"Mapbox enrichment failed (non-blocking): {e}")

            return result
            
        except OverpassError as e:
            fetch_time_ms = int((time.monotonic() - start_time) * 1000)
            logger.exception(f"Overpass API error in OSM fetch tool: {e}")
            return {
                "success": False,
                "error": f"Overpass API error: {e}",
                "fetch_time_ms": fetch_time_ms,
            }
        except Exception as e:
            fetch_time_ms = int((time.monotonic() - start_time) * 1000)
            logger.exception(f"Error in OSM fetch tool: {e}")
            return {
                "success": False,
                "error": str(e),
                "fetch_time_ms": fetch_time_ms,
            }
    
    async def close(self) -> None:
        """Clean up resources."""
        await self.osm_service.close()


# Tool schema for export
OSM_FETCH_TOOL_SCHEMA = {
    "name": FetchOSMTopologyTool.TOOL_NAME,
    "description": FetchOSMTopologyTool.TOOL_DESCRIPTION,
    "parameters": FetchOSMTopologyTool.TOOL_SCHEMA,
}
