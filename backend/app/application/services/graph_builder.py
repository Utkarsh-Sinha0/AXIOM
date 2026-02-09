"""
AXIOM Urban V2.0 - NetworkX Graph Builder

Converts parsed OpenStreetMap data into a NetworkX directed graph
for traffic network analysis.
"""

import logging
from dataclasses import dataclass
from typing import Any

import networkx as nx
from shapely.geometry import LineString, Point

from app.application.services.osm_parser import OSMNode, OSMWay, ParsedOSMData, haversine_distance

logger = logging.getLogger(__name__)

# Default capacity per lane per hour for highway types
# Based on Highway Capacity Manual guidelines
HIGHWAY_CAPACITY_PER_LANE = {
    "trunk": 2000,
    "trunk_link": 1800,
    "primary": 1800,
    "primary_link": 1600,
    "secondary": 1500,
    "secondary_link": 1400,
    "tertiary": 1200,
    "tertiary_link": 1100,
}

# Default free-flow speeds in km/h
HIGHWAY_SPEEDS = {
    "trunk": 80,
    "trunk_link": 60,
    "primary": 60,
    "primary_link": 50,
    "secondary": 50,
    "secondary_link": 40,
    "tertiary": 40,
    "tertiary_link": 30,
}


@dataclass
class JunctionInfo:
    """Information about a detected junction."""
    
    node_id: int
    lat: float
    lon: float
    degree: int
    junction_type: str
    has_traffic_signal: bool
    osm_node: OSMNode


@dataclass
class LinkInfo:
    """Information about a road link (edge)."""
    
    from_node: int
    to_node: int
    length_m: float
    highway_type: str
    lane_count: int
    capacity_vph: int
    free_flow_speed: int
    geometry: LineString
    osm_way_id: int
    osm_tags: dict[str, Any]


class GraphBuilder:
    """
    Builds a NetworkX directed graph from parsed OSM data.
    
    The graph represents the road network topology where:
    - Nodes represent road intersections (junctions)
    - Edges represent road segments (links)
    
    Two-way roads are represented as two directed edges (one for each direction).
    
    Usage:
        builder = GraphBuilder()
        graph = builder.build(parsed_osm_data)
        junctions = builder.find_junctions(graph)
    """
    
    def __init__(self):
        self._traffic_signal_nodes: set[int] = set()
    
    def build(self, data: ParsedOSMData) -> nx.DiGraph:
        """
        Build a NetworkX directed graph from parsed OSM data.
        
        Args:
            data: Parsed OSM data containing nodes and ways
        
        Returns:
            NetworkX DiGraph with nodes and edges
        """
        graph = nx.DiGraph()
        
        # Track traffic signal locations
        self._traffic_signal_nodes = {n.id for n in data.traffic_signals}
        
        # Add all highway ways to graph
        for way in data.highway_ways:
            self._add_way_to_graph(graph, way, data.nodes)
        
        logger.info(
            "Built road network graph",
            extra={
                "nodes": graph.number_of_nodes(),
                "edges": graph.number_of_edges(),
            },
        )
        
        return graph
    
    def _add_way_to_graph(
        self,
        graph: nx.DiGraph,
        way: OSMWay,
        nodes: dict[int, OSMNode],
    ) -> None:
        """
        Add an OSM way to the graph as edges.
        
        For two-way roads, adds edges in both directions.
        """
        node_refs = way.node_refs
        
        if len(node_refs) < 2:
            return
        
        highway_type = way.highway_type or "tertiary"
        lane_count = way.lane_count
        max_speed = way.max_speed or HIGHWAY_SPEEDS.get(highway_type, 40)
        capacity_per_lane = HIGHWAY_CAPACITY_PER_LANE.get(highway_type, 1200)
        capacity_vph = capacity_per_lane * lane_count
        
        # Create edges between consecutive nodes
        for i in range(len(node_refs) - 1):
            from_id = node_refs[i]
            to_id = node_refs[i + 1]
            
            # Get node coordinates
            from_node = nodes.get(from_id)
            to_node = nodes.get(to_id)
            
            if not from_node or not to_node:
                continue
            
            # Calculate edge length
            length_m = haversine_distance(
                from_node.lat, from_node.lon,
                to_node.lat, to_node.lon
            )
            
            # Create geometry
            geometry = LineString([
                (from_node.lon, from_node.lat),
                (to_node.lon, to_node.lat),
            ])
            
            # Edge attributes
            edge_attrs = {
                "length_m": length_m,
                "highway_type": highway_type,
                "lane_count": lane_count,
                "capacity_vph": capacity_vph,
                "free_flow_speed": max_speed,
                "geometry": geometry,
                "osm_way_id": way.id,
                "osm_tags": way.tags,
                "name": way.name,
            }
            
            # Add node attributes
            self._add_node_to_graph(graph, from_node)
            self._add_node_to_graph(graph, to_node)
            
            # Add forward edge
            graph.add_edge(from_id, to_id, **edge_attrs)
            
            # Add reverse edge for two-way roads
            if not way.is_oneway:
                # Reverse the geometry
                reverse_geometry = LineString([
                    (to_node.lon, to_node.lat),
                    (from_node.lon, from_node.lat),
                ])
                reverse_attrs = edge_attrs.copy()
                reverse_attrs["geometry"] = reverse_geometry
                graph.add_edge(to_id, from_id, **reverse_attrs)
    
    def _add_node_to_graph(self, graph: nx.DiGraph, node: OSMNode) -> None:
        """Add a node to the graph with its attributes."""
        if node.id not in graph:
            graph.add_node(
                node.id,
                lat=node.lat,
                lon=node.lon,
                osm_node_id=node.id,
                has_traffic_signal=node.id in self._traffic_signal_nodes,
                tags=node.tags,
            )
    
    def find_junctions(self, graph: nx.DiGraph) -> list[JunctionInfo]:
        """
        Find junction nodes in the graph.
        
        Junctions are nodes with degree > 2 (more than one incoming
        and one outgoing edge), indicating an intersection.
        
        Args:
            graph: NetworkX DiGraph
        
        Returns:
            List of JunctionInfo for detected junctions
        """
        junctions: list[JunctionInfo] = []
        
        for node_id, attrs in graph.nodes(data=True):
            # Calculate total degree (in + out)
            degree = graph.in_degree(node_id) + graph.out_degree(node_id)
            
            # Junction if more than 2 edges meet
            # (1 in + 1 out = pass-through, not a junction)
            if degree > 2:
                junction_type = self._classify_junction(degree)
                
                junctions.append(JunctionInfo(
                    node_id=node_id,
                    lat=attrs.get("lat", 0),
                    lon=attrs.get("lon", 0),
                    degree=degree,
                    junction_type=junction_type,
                    has_traffic_signal=attrs.get("has_traffic_signal", False),
                    osm_node=OSMNode(
                        id=node_id,
                        lat=attrs.get("lat", 0),
                        lon=attrs.get("lon", 0),
                        tags=attrs.get("tags", {}),
                    ),
                ))
        
        logger.info(f"Found {len(junctions)} junctions in graph")
        return junctions
    
    def _classify_junction(self, degree: int) -> str:
        """
        Classify junction type based on degree.
        
        Note: This is a simplified classification. A proper implementation
        would analyze the actual geometry and angles.
        """
        if degree == 3:
            return "T"
        elif degree == 4:
            return "4-way"
        elif degree == 5:
            return "5-way"
        elif degree == 6:
            return "Y"  # Could be Y or 3-way
        elif degree > 6:
            return "roundabout"  # Large degree often indicates roundabout
        return "unknown"
    
    def get_link_infos(self, graph: nx.DiGraph) -> list[LinkInfo]:
        """
        Extract link information from graph edges.
        
        Args:
            graph: NetworkX DiGraph
        
        Returns:
            List of LinkInfo for all edges
        """
        links: list[LinkInfo] = []
        
        for from_id, to_id, attrs in graph.edges(data=True):
            links.append(LinkInfo(
                from_node=from_id,
                to_node=to_id,
                length_m=attrs.get("length_m", 0),
                highway_type=attrs.get("highway_type", "tertiary"),
                lane_count=attrs.get("lane_count", 2),
                capacity_vph=attrs.get("capacity_vph", 1200),
                free_flow_speed=attrs.get("free_flow_speed", 40),
                geometry=attrs.get("geometry"),
                osm_way_id=attrs.get("osm_way_id", 0),
                osm_tags=attrs.get("osm_tags", {}),
            ))
        
        return links
    
    def calculate_total_length(self, graph: nx.DiGraph) -> float:
        """
        Calculate total road length in kilometers.
        
        Note: For two-way roads, only counts length once (divides by 2).
        """
        total_m = sum(
            attrs.get("length_m", 0)
            for _, _, attrs in graph.edges(data=True)
        )
        
        # Rough estimate: most roads are two-way, so divide by 2
        # This isn't perfect but gives a reasonable approximation
        return (total_m / 2) / 1000
    
    def calculate_bounding_box(
        self,
        graph: nx.DiGraph,
    ) -> tuple[float, float, float, float]:
        """
        Calculate the bounding box of all nodes.
        
        Returns:
            (min_lon, min_lat, max_lon, max_lat) tuple
        """
        if not graph.nodes():
            return (0, 0, 0, 0)
        
        lats = [attrs["lat"] for _, attrs in graph.nodes(data=True)]
        lons = [attrs["lon"] for _, attrs in graph.nodes(data=True)]
        
        return (min(lons), min(lats), max(lons), max(lats))
    
    def get_wkt_bbox(self, graph: nx.DiGraph) -> str:
        """Get bounding box as WKT POLYGON."""
        min_lon, min_lat, max_lon, max_lat = self.calculate_bounding_box(graph)
        return (
            f"POLYGON(("
            f"{min_lon} {min_lat}, "
            f"{max_lon} {min_lat}, "
            f"{max_lon} {max_lat}, "
            f"{min_lon} {max_lat}, "
            f"{min_lon} {min_lat}"
            f"))"
        )
