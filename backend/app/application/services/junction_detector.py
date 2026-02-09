"""
AXIOM Urban V3.0 - Junction Detector Service

Sprint 1 Task S1-T3: Identifies junctions where selected road type meets other road types.
Detects road type boundary intersections for analysis.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from app.models.road_types import RoadType, get_road_type_for_highway

logger = logging.getLogger(__name__)


@dataclass
class JunctionNode:
    """Represents a junction node where roads meet."""
    
    node_id: int
    lat: float
    lon: float
    connecting_ways: list[int] = field(default_factory=list)
    road_types: list[RoadType] = field(default_factory=list)
    is_boundary: bool = False  # True if multiple road types meet here
    is_traffic_signal: bool = False


@dataclass  
class JunctionDetectionResult:
    """Result of junction detection analysis."""
    
    junctions: list[JunctionNode]
    boundary_junctions: list[JunctionNode]  # Junctions where road types change
    total_ways: int
    filtered_ways: int


class JunctionDetector:
    """
    Detects junctions in road network data.
    
    Identifies nodes where:
    1. Multiple ways intersect
    2. Road types change (boundary junctions)
    3. Traffic signals are present
    """
    
    def __init__(self, target_road_types: list[RoadType] | None = None):
        """
        Initialize junction detector.
        
        Args:
            target_road_types: Road types to focus on. If None, detects all junctions.
        """
        self.target_road_types = target_road_types or []
    
    def detect_junctions(
        self,
        osm_data: dict[str, Any],
        target_road_types: list[RoadType] | None = None,
    ) -> JunctionDetectionResult:
        """
        Detect junctions from OSM data.
        
        Args:
            osm_data: Overpass API response with 'elements' containing nodes and ways
            target_road_types: Optional override of target road types
            
        Returns:
            JunctionDetectionResult with detected junctions
        """
        elements = osm_data.get("elements", [])
        target_types = target_road_types or self.target_road_types
        
        # Separate nodes and ways
        nodes: dict[int, dict[str, Any]] = {}
        ways: list[dict[str, Any]] = []
        traffic_signals: set[int] = set()
        
        for element in elements:
            if element.get("type") == "node":
                nodes[element["id"]] = element
                # Check if traffic signal
                if element.get("tags", {}).get("highway") == "traffic_signals":
                    traffic_signals.add(element["id"])
            elif element.get("type") == "way":
                ways.append(element)
        
        # Build node -> ways mapping and track road types at each node
        node_ways: dict[int, list[int]] = {}
        node_road_types: dict[int, set[RoadType]] = {}
        
        for way in ways:
            highway_tag = way.get("tags", {}).get("highway", "")
            road_type = get_road_type_for_highway(highway_tag)
            
            if road_type is None:
                continue
                
            way_id = way["id"]
            way_nodes = way.get("nodes", [])
            
            for node_id in way_nodes:
                if node_id not in node_ways:
                    node_ways[node_id] = []
                    node_road_types[node_id] = set()
                
                node_ways[node_id].append(way_id)
                node_road_types[node_id].add(road_type)
        
        # Find junctions (nodes with multiple ways)
        junctions: list[JunctionNode] = []
        boundary_junctions: list[JunctionNode] = []
        
        for node_id, way_ids in node_ways.items():
            # A junction has multiple ways meeting
            if len(way_ids) < 2:
                continue
            
            # Get node coordinates
            node = nodes.get(node_id)
            if not node:
                continue
            
            road_types_at_node = list(node_road_types.get(node_id, set()))
            is_boundary = len(road_types_at_node) > 1
            is_signal = node_id in traffic_signals
            
            junction = JunctionNode(
                node_id=node_id,
                lat=node.get("lat", 0.0),
                lon=node.get("lon", 0.0),
                connecting_ways=way_ids,
                road_types=road_types_at_node,
                is_boundary=is_boundary,
                is_traffic_signal=is_signal,
            )
            
            # Filter by target road types if specified
            if target_types and RoadType.ALL not in target_types:
                if not any(rt in target_types for rt in road_types_at_node):
                    continue
            
            junctions.append(junction)
            
            if is_boundary:
                boundary_junctions.append(junction)
        
        # Count ways
        total_ways = len(ways)
        filtered_ways = sum(
            1 for way in ways
            if get_road_type_for_highway(way.get("tags", {}).get("highway", "")) is not None
        )
        
        logger.info(
            f"Detected {len(junctions)} junctions, {len(boundary_junctions)} boundary junctions"
        )
        
        return JunctionDetectionResult(
            junctions=junctions,
            boundary_junctions=boundary_junctions,
            total_ways=total_ways,
            filtered_ways=filtered_ways,
        )
    
    def get_boundary_junctions_for_road_type(
        self,
        osm_data: dict[str, Any],
        primary_road_type: RoadType,
    ) -> list[JunctionNode]:
        """
        Get junctions where a specific road type meets other road types.
        
        Args:
            osm_data: Overpass API response
            primary_road_type: The road type to find boundaries for
            
        Returns:
            List of junction nodes at road type boundaries
        """
        result = self.detect_junctions(osm_data)
        
        boundary_junctions = []
        for junction in result.boundary_junctions:
            # Must include the primary road type
            if primary_road_type in junction.road_types:
                boundary_junctions.append(junction)
        
        return boundary_junctions
