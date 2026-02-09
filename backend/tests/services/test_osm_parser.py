"""
Tests for OSM Response Parser.

TASK-4.2 and TASK-4.4 validation tests.
"""

import pytest
from app.application.services.osm_parser import (
    OSMParser,
    OSMNode,
    OSMWay,
    Institution,
    ParsedOSMData,
    haversine_distance,
)


# Sample Overpass API response for testing
SAMPLE_RESPONSE = {
    "elements": [
        # Nodes
        {"type": "node", "id": 1, "lat": 12.9172, "lon": 77.6412},
        {"type": "node", "id": 2, "lat": 12.9180, "lon": 77.6420},
        {"type": "node", "id": 3, "lat": 12.9175, "lon": 77.6415},
        
        # Traffic signal
        {
            "type": "node",
            "id": 4,
            "lat": 12.9172,
            "lon": 77.6412,
            "tags": {"highway": "traffic_signals"},
        },
        
        # School
        {
            "type": "node",
            "id": 5,
            "lat": 12.9173,
            "lon": 77.6413,
            "tags": {"amenity": "school", "name": "Test School"},
        },
        
        # Highway way
        {
            "type": "way",
            "id": 100,
            "nodes": [1, 2, 3],
            "tags": {
                "highway": "primary",
                "name": "Main Street",
                "lanes": "4",
                "maxspeed": "60",
            },
        },
        
        # One-way road
        {
            "type": "way",
            "id": 101,
            "nodes": [2, 3],
            "tags": {
                "highway": "secondary",
                "oneway": "yes",
            },
        },
    ]
}


class TestHaversineDistance:
    """Test Haversine distance calculation."""
    
    def test_same_point(self):
        """Distance to same point should be zero."""
        dist = haversine_distance(12.9172, 77.6412, 12.9172, 77.6412)
        assert dist == pytest.approx(0, abs=0.01)
    
    def test_known_distance(self):
        """Test with known distance between two points."""
        # ~100m apart
        dist = haversine_distance(12.9172, 77.6412, 12.9180, 77.6412)
        assert 80 < dist < 120


class TestOSMNode:
    """Test OSMNode dataclass."""
    
    def test_basic_node(self):
        """Test basic node creation."""
        node = OSMNode(id=1, lat=12.9172, lon=77.6412)
        
        assert node.id == 1
        assert node.lat == 12.9172
        assert node.lon == 77.6412
        assert not node.is_traffic_signal
        assert not node.is_institution
    
    def test_traffic_signal_node(self):
        """Test traffic signal detection."""
        node = OSMNode(
            id=1,
            lat=12.9172,
            lon=77.6412,
            tags={"highway": "traffic_signals"},
        )
        
        assert node.is_traffic_signal
    
    def test_institution_node(self):
        """Test institution detection."""
        node = OSMNode(
            id=1,
            lat=12.9172,
            lon=77.6412,
            tags={"amenity": "school", "name": "Test School"},
        )
        
        assert node.is_institution
        assert node.institution_type == "school"
        assert node.institution_name == "Test School"


class TestOSMWay:
    """Test OSMWay dataclass."""
    
    def test_basic_way(self):
        """Test basic way creation."""
        way = OSMWay(
            id=100,
            node_refs=[1, 2, 3],
            tags={"highway": "primary"},
        )
        
        assert way.id == 100
        assert way.highway_type == "primary"
        assert way.is_highway
        assert not way.is_oneway
    
    def test_oneway_road(self):
        """Test one-way road detection."""
        way = OSMWay(
            id=100,
            node_refs=[1, 2],
            tags={"highway": "primary", "oneway": "yes"},
        )
        
        assert way.is_oneway
    
    def test_lane_count(self):
        """Test lane count parsing."""
        way = OSMWay(
            id=100,
            node_refs=[1, 2],
            tags={"highway": "primary", "lanes": "4"},
        )
        
        assert way.lane_count == 4
    
    def test_lane_count_default(self):
        """Test default lane count."""
        # Two-way default
        way = OSMWay(id=100, node_refs=[1, 2], tags={"highway": "primary"})
        assert way.lane_count == 2
        
        # One-way default
        way_oneway = OSMWay(
            id=100,
            node_refs=[1, 2],
            tags={"highway": "primary", "oneway": "yes"},
        )
        assert way_oneway.lane_count == 1
    
    def test_max_speed(self):
        """Test max speed parsing."""
        way = OSMWay(
            id=100,
            node_refs=[1, 2],
            tags={"highway": "primary", "maxspeed": "60"},
        )
        
        assert way.max_speed == 60
    
    def test_max_speed_mph(self):
        """Test mph to km/h conversion."""
        way = OSMWay(
            id=100,
            node_refs=[1, 2],
            tags={"highway": "primary", "maxspeed": "40 mph"},
        )
        
        # 40 mph ≈ 64 km/h
        assert way.max_speed == pytest.approx(64, abs=1)


class TestOSMParser:
    """Test OSMParser class."""
    
    def test_parse_response(self):
        """Test parsing complete Overpass response."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        assert isinstance(data, ParsedOSMData)
        assert data.node_count > 0
        assert data.way_count > 0
    
    def test_parse_nodes(self):
        """Test node parsing."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        # Should have all nodes
        assert 1 in data.nodes
        assert 2 in data.nodes
        
        # Check node data
        node1 = data.nodes[1]
        assert node1.lat == 12.9172
        assert node1.lon == 77.6412
    
    def test_parse_ways(self):
        """Test way parsing."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        highway_ways = data.highway_ways
        assert len(highway_ways) >= 1
        
        # Check primary road
        primary_ways = [w for w in highway_ways if w.highway_type == "primary"]
        assert len(primary_ways) == 1
        assert primary_ways[0].node_refs == [1, 2, 3]
    
    def test_parse_traffic_signals(self):
        """Test traffic signal detection."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        assert len(data.traffic_signals) == 1
        assert data.traffic_signals[0].id == 4
    
    def test_parse_institutions(self):
        """Test institution parsing."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        assert len(data.institutions) >= 1
        
        school = next(
            (i for i in data.institutions if i.institution_type == "school"),
            None,
        )
        assert school is not None
        assert school.name == "Test School"
    
    def test_find_institutions_near_junction(self):
        """Test finding institutions near a junction (TASK-4.4)."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        # Find institutions near the junction at (12.9172, 77.6412)
        nearby = parser.find_institutions_near_junction(
            data,
            lat=12.9172,
            lon=77.6412,
            max_distance_m=200.0,
        )
        
        assert len(nearby) >= 1
        
        # Check institution data
        for inst in nearby:
            assert inst["distance_m"] <= 200
            assert "type" in inst
            assert "osm_id" in inst
    
    def test_associate_institutions_with_junctions(self):
        """Test bulk institution-junction association."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        junctions = [
            (1, 12.9172, 77.6412),
            (2, 12.9180, 77.6420),
        ]
        
        associations = parser.associate_institutions_with_junctions(
            data, junctions, max_distance_m=200.0
        )
        
        # Junction 1 should have nearby school
        assert 1 in associations
        assert len(associations[1]) >= 1


class TestParsedOSMData:
    """Test ParsedOSMData container."""
    
    def test_highway_ways_filter(self):
        """Test highway ways filtering."""
        parser = OSMParser()
        data = parser.parse(SAMPLE_RESPONSE)
        
        # Should only return highway ways
        for way in data.highway_ways:
            assert way.is_highway

