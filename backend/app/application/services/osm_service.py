"""
AXIOM Urban V3.0 - OSM Service

Service for fetching, parsing, and persisting OpenStreetMap road network data.
Orchestrates the flow between OSMClient, OSMParser, GraphBuilder, and CorridorService.
"""

import logging
import time
import uuid
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.cache.redis import CacheService
from app.infrastructure.external.osm_client import OSMClient, OverpassError
from app.application.services.corridor_service import CorridorService
from app.application.services.graph_builder import GraphBuilder
from app.application.services.osm_parser import OSMParser, ParsedOSMData
from app.infrastructure.database.models.corridors import Corridor

logger = logging.getLogger(__name__)


class OSMService:
    """
    Service to manage OSM data fetching and graph construction.
    """

    def __init__(
        self,
        session: AsyncSession,
        cache: Optional[CacheService] = None,
        osm_client: Optional[OSMClient] = None,
    ):
        self.session = session
        self.cache = cache or CacheService()
        self.osm_client = osm_client or OSMClient()
        self.parser = OSMParser()
        self.builder = GraphBuilder()
        self.corridor_service = CorridorService(session)

    async def fetch_corridor_network(
        self,
        job_id: UUID,
        lat: float,
        lon: float,
        radius_m: int,
        road_type: str | None = None,
    ) -> dict[str, Any]:
        """
        Fetch OSM data, build graph, and persist corridor.
        
        Args:
            job_id: Analysis Job UUID
            lat: Center latitude
            lon: Center longitude
            radius_m: Search radius in meters
            
        Returns:
            Dictionary containing operation results and corridor ID.
        """
        start_time = time.monotonic()
        cached = False
        
        logger.info(
            "Starting OSM corridor fetch",
            extra={
                "job_id": str(job_id),
                "lat": lat,
                "lon": lon,
                "radius_m": radius_m,
            },
        )

        try:
            # Step 1: Check cache (include road filter in key)
            from app.models.road_types import road_filter_key, road_types_for_environment

            road_types = road_types_for_environment(road_type)
            filter_key = road_filter_key(road_types)
            osm_data = await self.cache.get_osm(lat, lon, radius_m, filter_key=filter_key)
            
            if osm_data:
                cached = True
                logger.info("Using cached OSM data")
            else:
                # Step 2: Fetch from Overpass API
                logger.info("Fetching from Overpass API")
                osm_data = await self.osm_client.fetch_highways(
                    lat=lat,
                    lon=lon,
                    radius_m=radius_m,
                    road_types=road_types,
                )
                
                # Cache the response
                await self.cache.set_osm(lat, lon, radius_m, osm_data, filter_key=filter_key)
            
            # Step 3: Parse the response
            parsed_data = self.parser.parse(osm_data)
            
            if parsed_data.node_count == 0:
                raise ValueError("No road network data found at this location")
            
            # Step 4: Build NetworkX graph
            graph = self.builder.build(parsed_data)
            
            if graph.number_of_edges() == 0:
                raise ValueError("No highway segments found in the data")
            
            # Step 5: Persist to database
            corridor_id = await self.corridor_service.persist(
                job_id=job_id,
                graph=graph,
                parsed_data=parsed_data,
                raw_osm=osm_data,
                center_lat=lat,
                center_lon=lon,
            )
            
            fetch_time_ms = int((time.monotonic() - start_time) * 1000)
            
            # Step 6: Find junctions for metadata
            junctions = self.builder.find_junctions(graph)
            
            result = {
                "success": True,
                "corridor_id": str(corridor_id),
                "node_count": graph.number_of_nodes(),
                "edge_count": graph.number_of_edges(),
                "junction_count": len(junctions),
                "total_length_km": self.builder.calculate_total_length(graph),
                "signal_count": len(parsed_data.traffic_signals),
                "institution_count": len(parsed_data.institutions),
                "cached": cached,
                "fetch_time_ms": fetch_time_ms,
            }
            
            logger.info("OSM corridor fetch completed", extra=result)
            return result
            
        except OverpassError as e:
            logger.error(f"Overpass API error: {e}")
            raise
        except Exception as e:
            logger.exception(f"Error in OSM service: {e}")
            raise

    async def close(self) -> None:
        """Clean up resources."""
        await self.osm_client.close()
