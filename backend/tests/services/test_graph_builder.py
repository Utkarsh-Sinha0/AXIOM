"""
Tests for NetworkX Graph Builder.

TASK-4.3 validation tests.
"""

import pytest
import networkx as nx

from app.application.services.graph_builder import (
    GraphBuilder,
    JunctionInfo,
    LinkInfo,
    HIGHWAY_CAPACITY_PER_LANE,
    HIGHWAY_SPEEDS,
)
from app.application.services.osm_parser import OSMParser, OSMNode, OSMWay, ParsedOSMData


# Sample data for testing
SAMPLE_RESPONSE = {
    "elements": [
        # 4-way intersection nodes
        {"type": "node", "id": 1, "lat": 12.9170, "lon": 77.6410},
        {"type": "node", "id": 2, "lat": 12.9180, "lon": 77.6410},
        {"type": "node", "id": 3, "lat": 12.9175, "lon": 77.6415},
        {"type": "node", "id": 4, "lat": 12.9175, "lon": 77.6405},
        {"type": "node", "id": 5, "lat": 12.9175, "lon": 77.6410},  # Center junction
        
        # Traffic signal at center
        {
            "type": "node",
            "id": 5,
            "lat": 12.9175,
            "lon": 77.6410,
            "tags": {"highway": "traffic_signals"},
        },
        
        # Roads connecting to center
        {"type": "way", "id": 100, "nodes": [1, 5], "tags": {"highway": "primary", "lanes": "4"}},
        {"type": "way", "id": 101, "nodes": [5, 2], "tags": {"highway": "primary", "lanes": "4"}},
        {"type": "way", "id": 102, "nodes": [3, 5], "tags": {"highway": "secondary", "lanes": "2"}},
        {"type": "way", "id": 103, "nodes": [5, 4], "tags": {"highway": "secondary", "lanes": "2"}},
        
        # One-way road
        {"type": "way", "id": 104, "nodes": [1, 3], "tags": {"highway": "tertiary", "oneway": "yes"}},
    ]
}


@pytest.fixture
def parsed_data():
    """Create parsed OSM data for testing."""
    parser = OSMParser()
    return parser.parse(SAMPLE_RESPONSE)


@pytest.fixture
def builder():
    """Create GraphBuilder instance."""
    return GraphBuilder()


class TestGraphBuilder:
    """Test GraphBuilder class."""
    
    def test_build_graph(self, builder, parsed_data):
        """Test building NetworkX graph from OSM data."""
        graph = builder.build(parsed_data)
        
        assert isinstance(graph, nx.DiGraph)
        assert graph.number_of_nodes() > 0
        assert graph.number_of_edges() > 0
    
    def test_two_way_roads(self, builder, parsed_data):
        """Test that two-way roads create edges in both directions."""
        graph = builder.build(parsed_data)
        
        # Primary roads are two-way, should have edges both ways
        # Way 100: [1, 5] should have edges 1->5 and 5->1
        assert graph.has_edge(1, 5)
        assert graph.has_edge(5, 1)
    
    def test_one_way_roads(self, builder, parsed_data):
        """Test that one-way roads only create one edge."""
        graph = builder.build(parsed_data)
        
        # Way 104: [1, 3] with oneway=yes
        assert graph.has_edge(1, 3)
        assert not graph.has_edge(3, 1)
    
    def test_edge_attributes(self, builder, parsed_data):
        """Test that edges have required attributes."""
        graph = builder.build(parsed_data)
        
        for u, v, attrs in graph.edges(data=True):
            assert "length_m" in attrs
            assert attrs["length_m"] > 0
            
            assert "highway_type" in attrs
            assert "lane_count" in attrs
            assert "capacity_vph" in attrs
            assert "free_flow_speed" in attrs
            assert "geometry" in attrs
            assert "osm_way_id" in attrs
    
    def test_node_attributes(self, builder, parsed_data):
        """Test that nodes have required attributes."""
        graph = builder.build(parsed_data)
        
        for node_id, attrs in graph.nodes(data=True):
            assert "lat" in attrs
            assert "lon" in attrs
            assert "osm_node_id" in attrs
            assert "has_traffic_signal" in attrs


class TestJunctionDetection:
    """Test junction detection."""
    
    def test_find_junctions(self, builder, parsed_data):
        """Test finding junctions (degree > 2)."""
        graph = builder.build(parsed_data)
        junctions = builder.find_junctions(graph)
        
        # Should find the center junction (node 5)
        assert len(junctions) > 0
        
        # All junctions should have degree > 2
        for j in junctions:
            degree = graph.in_degree(j.node_id) + graph.out_degree(j.node_id)
            assert degree > 2
    
    def test_junction_classification(self, builder):
        """Test junction type classification."""
        # T-junction (3 edges)
        assert builder._classify_junction(3) == "T"
        
        # 4-way intersection
        assert builder._classify_junction(4) == "4-way"
        
        # Large junction (potential roundabout)
        assert builder._classify_junction(8) == "roundabout"
    
    def test_junction_info(self, builder, parsed_data):
        """Test JunctionInfo data structure."""
        graph = builder.build(parsed_data)
        junctions = builder.find_junctions(graph)
        
        for j in junctions:
            assert isinstance(j, JunctionInfo)
            assert j.node_id is not None
            assert isinstance(j.lat, float)
            assert isinstance(j.lon, float)
            assert j.degree > 2
            assert j.junction_type in ["T", "4-way", "5-way", "Y", "roundabout", "unknown"]


class TestLinkInfo:
    """Test link information extraction."""
    
    def test_get_link_infos(self, builder, parsed_data):
        """Test extracting link information."""
        graph = builder.build(parsed_data)
        links = builder.get_link_infos(graph)
        
        assert len(links) > 0
        
        for link in links:
            assert isinstance(link, LinkInfo)
            assert link.from_node is not None
            assert link.to_node is not None
            assert link.length_m > 0


class TestGraphMetrics:
    """Test graph metric calculations."""
    
    def test_calculate_total_length(self, builder, parsed_data):
        """Test total road length calculation."""
        graph = builder.build(parsed_data)
        total_km = builder.calculate_total_length(graph)
        
        assert total_km > 0
        assert isinstance(total_km, float)
    
    def test_calculate_bounding_box(self, builder, parsed_data):
        """Test bounding box calculation."""
        graph = builder.build(parsed_data)
        min_lon, min_lat, max_lon, max_lat = builder.calculate_bounding_box(graph)
        
        assert min_lat < max_lat
        assert min_lon < max_lon
        
        # Should contain all nodes
        for node_id, attrs in graph.nodes(data=True):
            assert min_lat <= attrs["lat"] <= max_lat
            assert min_lon <= attrs["lon"] <= max_lon
    
    def test_get_wkt_bbox(self, builder, parsed_data):
        """Test WKT bounding box format."""
        graph = builder.build(parsed_data)
        wkt = builder.get_wkt_bbox(graph)
        
        assert wkt.startswith("POLYGON((")
        assert wkt.endswith("))")


class TestDefaultCapacities:
    """Test default highway capacities and speeds."""
    
    def test_highway_capacities_exist(self):
        """Test that capacities are defined for common types."""
        for hw_type in ["primary", "secondary", "tertiary", "trunk"]:
            assert hw_type in HIGHWAY_CAPACITY_PER_LANE
    
    def test_highway_speeds_exist(self):
        """Test that speeds are defined for common types."""
        for hw_type in ["primary", "secondary", "tertiary", "trunk"]:
            assert hw_type in HIGHWAY_SPEEDS
    
    def test_capacity_ordering(self):
        """Test that trunk > primary > secondary > tertiary."""
        assert HIGHWAY_CAPACITY_PER_LANE["trunk"] > HIGHWAY_CAPACITY_PER_LANE["primary"]
        assert HIGHWAY_CAPACITY_PER_LANE["primary"] > HIGHWAY_CAPACITY_PER_LANE["secondary"]
        assert HIGHWAY_CAPACITY_PER_LANE["secondary"] > HIGHWAY_CAPACITY_PER_LANE["tertiary"]

