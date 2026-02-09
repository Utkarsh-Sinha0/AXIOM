"""
AXIOM Urban V2.0 - Corridor Persistence Service

Saves NetworkX road network graphs to PostGIS database tables.
"""

import logging
import uuid
from datetime import datetime
from typing import Any

import networkx as nx
from shapely.geometry import LineString
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models.corridors import Corridor, CorridorJunction, CorridorLink
from app.application.services.graph_builder import GraphBuilder, JunctionInfo
from app.application.services.osm_parser import OSMParser, ParsedOSMData

logger = logging.getLogger(__name__)


class CorridorService:
    """
    Service for persisting road network corridors to the database.
    
    Takes a NetworkX graph and saves it as:
    - Corridor: Overall network metadata
    - CorridorJunction: Junction nodes
    - CorridorLink: Road segment edges
    
    Usage:
        service = CorridorService(session)
        corridor_id = await service.persist(job_id, graph, parsed_data, raw_osm)
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.parser = OSMParser()
        self.builder = GraphBuilder()
    
    async def persist(
        self,
        job_id: uuid.UUID,
        graph: nx.DiGraph,
        parsed_data: ParsedOSMData,
        raw_osm: dict[str, Any] | None = None,
        center_lat: float | None = None,
        center_lon: float | None = None,
    ) -> uuid.UUID:
        """
        Persist a NetworkX graph to the database.
        
        Args:
            job_id: Analysis job ID
            graph: NetworkX directed graph
            parsed_data: Parsed OSM data
            raw_osm: Raw OSM response for debugging (optional)
            center_lat: Center latitude for the corridor
            center_lon: Center longitude for the corridor
        
        Returns:
            Corridor UUID
        """
        # Calculate metadata
        node_count = graph.number_of_nodes()
        edge_count = graph.number_of_edges()
        total_length_km = self.builder.calculate_total_length(graph)
        bbox_wkt = self.builder.get_wkt_bbox(graph)
        
        # Use provided center or calculate from graph
        if center_lat is None or center_lon is None:
            min_lon, min_lat, max_lon, max_lat = self.builder.calculate_bounding_box(graph)
            center_lat = (min_lat + max_lat) / 2
            center_lon = (min_lon + max_lon) / 2
        
        center_wkt = f"POINT({center_lon} {center_lat})"
        
        # Create corridor record
        corridor = Corridor(
            job_id=job_id,
            bbox=bbox_wkt,
            center=center_wkt,
            node_count=node_count,
            edge_count=edge_count,
            total_length_km=total_length_km,
            osm_raw=raw_osm,
            imported_at=datetime.utcnow(),
        )
        
        self.session.add(corridor)
        await self.session.flush()  # Get corridor.id
        
        corridor_id = corridor.id
        
        logger.info(
            "Creating corridor",
            extra={
                "corridor_id": str(corridor_id),
                "nodes": node_count,
                "edges": edge_count,
                "length_km": total_length_km,
            },
        )
        
        # Find junctions (nodes with degree > 2)
        junctions = self.builder.find_junctions(graph)
        
        # Create mapping from OSM node ID to database junction ID
        osm_to_db_junction: dict[int, int] = {}
        
        # Persist junctions
        for junction in junctions:
            db_junction = await self._create_junction(
                corridor_id, junction, parsed_data, graph
            )
            osm_to_db_junction[junction.node_id] = db_junction.id
        
        # For non-junction nodes that are endpoints, we still need to track them
        # to create links properly
        all_osm_to_db: dict[int, int] = osm_to_db_junction.copy()
        
        # Create junctions for edge endpoints that aren't already junctions
        for from_id, to_id, attrs in graph.edges(data=True):
            for node_id in [from_id, to_id]:
                if node_id not in all_osm_to_db:
                    # Create a simple junction for this endpoint
                    node_attrs = graph.nodes.get(node_id, {})
                    
                    db_junction = CorridorJunction(
                        corridor_id=corridor_id,
                        osm_node_id=node_id,
                        location=f"POINT({node_attrs.get('lon', 0)} {node_attrs.get('lat', 0)})",
                        junction_type="endpoint",
                        control_type="uncontrolled",
                        lane_count=attrs.get("lane_count", 2),
                    )
                    
                    self.session.add(db_junction)
                    await self.session.flush()
                    all_osm_to_db[node_id] = db_junction.id
        
        # Persist links
        await self._persist_links(corridor_id, graph, all_osm_to_db)
        
        await self.session.commit()
        
        logger.info(
            "Corridor persisted successfully",
            extra={
                "corridor_id": str(corridor_id),
                "junctions": len(all_osm_to_db),
            },
        )
        
        return corridor_id
    
    async def _create_junction(
        self,
        corridor_id: uuid.UUID,
        junction: JunctionInfo,
        parsed_data: ParsedOSMData,
        graph: nx.DiGraph,
    ) -> CorridorJunction:
        """Create a junction record in the database."""
        
        # Determine control type
        control_type = "uncontrolled"
        if junction.has_traffic_signal:
            control_type = "signal"
        
        # Find nearby institutions
        nearby_institutions = self.parser.find_institutions_near_junction(
            parsed_data, junction.lat, junction.lon, max_distance_m=200.0
        )
        
        # Estimate lane count from connected edges
        lane_counts = []
        for neighbor in graph.predecessors(junction.node_id):
            edge_data = graph.get_edge_data(neighbor, junction.node_id)
            if edge_data:
                lane_counts.append(edge_data.get("lane_count", 2))
        for neighbor in graph.successors(junction.node_id):
            edge_data = graph.get_edge_data(junction.node_id, neighbor)
            if edge_data:
                lane_counts.append(edge_data.get("lane_count", 2))
        
        avg_lanes = round(sum(lane_counts) / len(lane_counts)) if lane_counts else 2
        
        location_wkt = f"POINT({junction.lon} {junction.lat})"
        
        db_junction = CorridorJunction(
            corridor_id=corridor_id,
            osm_node_id=junction.node_id,
            location=location_wkt,
            junction_type=junction.junction_type,
            control_type=control_type,
            lane_count=avg_lanes,
            nearby_institutions=nearby_institutions if nearby_institutions else None,
        )
        
        self.session.add(db_junction)
        await self.session.flush()
        
        return db_junction
    
    async def _persist_links(
        self,
        corridor_id: uuid.UUID,
        graph: nx.DiGraph,
        osm_to_db: dict[int, int],
    ) -> None:
        """Persist all links (edges) to the database."""
        
        links_created = 0
        
        for from_osm, to_osm, attrs in graph.edges(data=True):
            from_db = osm_to_db.get(from_osm)
            to_db = osm_to_db.get(to_osm)
            
            if from_db is None or to_db is None:
                logger.warning(
                    f"Skipping edge {from_osm}->{to_osm}: junction not found"
                )
                continue
            
            # Convert geometry to WKT
            geometry: LineString | None = attrs.get("geometry")
            if geometry:
                path_wkt = geometry.wkt
            else:
                # Fallback: create line from node coordinates
                from_attrs = graph.nodes.get(from_osm, {})
                to_attrs = graph.nodes.get(to_osm, {})
                path_wkt = (
                    f"LINESTRING("
                    f"{from_attrs.get('lon', 0)} {from_attrs.get('lat', 0)}, "
                    f"{to_attrs.get('lon', 0)} {to_attrs.get('lat', 0)}"
                    f")"
                )
            
            link = CorridorLink(
                corridor_id=corridor_id,
                from_junction=from_db,
                to_junction=to_db,
                path=path_wkt,
                length_m=attrs.get("length_m", 0),
                highway_type=attrs.get("highway_type"),
                lane_count=attrs.get("lane_count", 2),
                capacity_vph=attrs.get("capacity_vph"),
                free_flow_speed=attrs.get("free_flow_speed"),
                osm_way_id=attrs.get("osm_way_id"),
                osm_tags=attrs.get("osm_tags"),
            )
            
            self.session.add(link)
            links_created += 1
        
        await self.session.flush()
        
        logger.info(f"Created {links_created} corridor links")
    
    async def get_corridor_by_job(self, job_id: uuid.UUID) -> Corridor | None:
        """Get corridor for a job ID."""
        result = await self.session.execute(
            select(Corridor).where(Corridor.job_id == job_id)
        )
        return result.scalar_one_or_none()
    
    async def get_corridor_summary(self, corridor_id: uuid.UUID) -> dict[str, Any]:
        """Get summary statistics for a corridor."""
        corridor = await self.session.get(Corridor, corridor_id)
        
        if not corridor:
            return {}
        
        # Count junctions by type
        junctions_result = await self.session.execute(
            select(CorridorJunction).where(
                CorridorJunction.corridor_id == corridor_id
            )
        )
        junctions = junctions_result.scalars().all()
        
        junction_types: dict[str, int] = {}
        signal_count = 0
        for j in junctions:
            jtype = j.junction_type or "unknown"
            junction_types[jtype] = junction_types.get(jtype, 0) + 1
            if j.control_type == "signal":
                signal_count += 1
        
        return {
            "corridor_id": str(corridor_id),
            "node_count": corridor.node_count,
            "edge_count": corridor.edge_count,
            "total_length_km": float(corridor.total_length_km),
            "junction_count": len(junctions),
            "junction_types": junction_types,
            "signal_count": signal_count,
            "imported_at": corridor.imported_at.isoformat(),
        }
