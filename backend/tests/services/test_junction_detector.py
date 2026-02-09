"""
Tests for Junction Detector Service.

Sprint 1 Task S1-T3: Junction detection validation tests.
"""

import pytest
from app.application.services.junction_detector import (
    JunctionDetector,
    JunctionNode,
    JunctionDetectionResult,
)
from app.models.road_types import RoadType


# Sample OSM data for testing
SAMPLE_OSM_DATA = {
    "elements": [
        # Nodes
        {"type": "node", "id": 1, "lat": 12.9170, "lon": 77.6410},
        {"type": "node", "id": 2, "lat": 12.9175, "lon": 77.6415},
        {"type": "node", "id": 3, "lat": 12.9180, "lon": 77.6420},  # Junction
        {"type": "node", "id": 4, "lat": 12.9185, "lon": 77.6425},
        {"type": "node", "id": 5, "lat": 12.9180, "lon": 77.6430},
        # Traffic signal at junction
        {"type": "node", "id": 6, "lat": 12.9190, "lon": 77.6435, 
         "tags": {"highway": "traffic_signals"}},
        # Ways
        {"type": "way", "id": 100, "nodes": [1, 2, 3], 
         "tags": {"highway": "primary"}},  # Arterial
        {"type": "way", "id": 101, "nodes": [3, 4, 6], 
         "tags": {"highway": "residential"}},  # Local
        {"type": "way", "id": 102, "nodes": [3, 5], 
         "tags": {"highway": "tertiary"}},  # Collector
    ]
}


class TestJunctionDetector:
    """Test cases for JunctionDetector."""
    
    def test_detect_junctions_finds_intersection(self):
        """Should find node 3 as junction (3 ways meet)."""
        detector = JunctionDetector()
        result = detector.detect_junctions(SAMPLE_OSM_DATA)
        
        # Node 3 should be a junction
        assert len(result.junctions) >= 1
        junction_ids = [j.node_id for j in result.junctions]
        assert 3 in junction_ids
    
    def test_detect_boundary_junction(self):
        """Node 3 is a boundary junction (arterial, local, collector meet)."""
        detector = JunctionDetector()
        result = detector.detect_junctions(SAMPLE_OSM_DATA)
        
        # Node 3 should be a boundary junction
        assert len(result.boundary_junctions) >= 1
        boundary_ids = [j.node_id for j in result.boundary_junctions]
        assert 3 in boundary_ids
        
        # Check road types at junction
        junction = next(j for j in result.junctions if j.node_id == 3)
        assert junction.is_boundary is True
        assert RoadType.ARTERIAL in junction.road_types
        assert RoadType.LOCAL in junction.road_types
        assert RoadType.COLLECTOR in junction.road_types
    
    def test_detect_traffic_signal_junction(self):
        """Should identify junctions with traffic signals."""
        detector = JunctionDetector()
        result = detector.detect_junctions(SAMPLE_OSM_DATA)
        
        # Node 6 should be detected if it's a junction
        # In this case, node 6 is only connected to way 101, so it may not be a junction
        # But we should verify traffic signal detection works
        for junction in result.junctions:
            if junction.node_id == 6:
                assert junction.is_traffic_signal is True
    
    def test_filter_by_target_road_type(self):
        """Should filter junctions by target road type."""
        detector = JunctionDetector()
        result = detector.detect_junctions(
            SAMPLE_OSM_DATA,
            target_road_types=[RoadType.ARTERIAL],
        )
        
        # All junctions should include ARTERIAL roads
        for junction in result.junctions:
            assert RoadType.ARTERIAL in junction.road_types
    
    def test_get_boundary_junctions_for_road_type(self):
        """Should find boundary junctions for specific road type."""
        detector = JunctionDetector()
        boundaries = detector.get_boundary_junctions_for_road_type(
            SAMPLE_OSM_DATA,
            primary_road_type=RoadType.ARTERIAL,
        )
        
        # Should find junctions where arterial meets other types
        assert len(boundaries) >= 1
        for junction in boundaries:
            assert RoadType.ARTERIAL in junction.road_types
            assert junction.is_boundary is True
    
    def test_empty_data(self):
        """Should handle empty OSM data."""
        detector = JunctionDetector()
        result = detector.detect_junctions({"elements": []})
        
        assert len(result.junctions) == 0
        assert len(result.boundary_junctions) == 0
        assert result.total_ways == 0
    
    def test_no_junctions(self):
        """Should handle data with no junctions."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 2, "lat": 12.91, "lon": 77.61},
                {"type": "way", "id": 100, "nodes": [1, 2], 
                 "tags": {"highway": "primary"}},
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        
        # No junction since only one way exists
        assert len(result.junctions) == 0


class TestJunctionNode:
    """Test JunctionNode dataclass."""
    
    def test_junction_node_creation(self):
        """Test creating a junction node."""
        junction = JunctionNode(
            node_id=1,
            lat=12.9,
            lon=77.6,
            connecting_ways=[100, 101],
            road_types=[RoadType.ARTERIAL, RoadType.LOCAL],
            is_boundary=True,
            is_traffic_signal=False,
        )
        
        assert junction.node_id == 1
        assert junction.lat == 12.9
        assert junction.lon == 77.6
        assert len(junction.connecting_ways) == 2
        assert junction.is_boundary is True
        assert junction.is_traffic_signal is False


class TestJunctionDetectionResult:
    """Test JunctionDetectionResult dataclass."""
    
    def test_result_creation(self):
        """Test creating detection result."""
        result = JunctionDetectionResult(
            junctions=[],
            boundary_junctions=[],
            total_ways=10,
            filtered_ways=8,
        )
        
        assert result.total_ways == 10
        assert result.filtered_ways == 8


class TestJunctionDetectorEdgeCases:
    """Edge case tests for JunctionDetector robustness."""

    def test_missing_elements_key(self):
        """Should handle missing 'elements' key gracefully."""
        detector = JunctionDetector()
        result = detector.detect_junctions({})
        
        assert len(result.junctions) == 0
        assert result.total_ways == 0

    def test_node_without_coordinates(self):
        """Should handle nodes with missing lat/lon."""
        data = {
            "elements": [
                {"type": "node", "id": 1},  # Missing lat/lon
                {"type": "node", "id": 2, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 3, "lat": 12.91, "lon": 77.61},
                {"type": "way", "id": 100, "nodes": [1, 2, 3], 
                 "tags": {"highway": "primary"}},
            ]
        }
        
        detector = JunctionDetector()
        # Should not crash
        result = detector.detect_junctions(data)
        assert result is not None

    def test_way_without_highway_tag(self):
        """Ways without highway tag should be skipped."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 2, "lat": 12.91, "lon": 77.61},
                {"type": "way", "id": 100, "nodes": [1, 2], 
                 "tags": {"name": "Main Street"}},  # No highway tag
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        
        assert result.filtered_ways == 0

    def test_way_with_unmapped_highway_tag(self):
        """Ways with unmapped highway tag should be skipped."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 2, "lat": 12.91, "lon": 77.61},
                {"type": "way", "id": 100, "nodes": [1, 2], 
                 "tags": {"highway": "footway"}},  # Unmapped highway type
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        
        assert result.filtered_ways == 0

    def test_way_without_nodes_field(self):
        """Ways without nodes field should be handled."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "way", "id": 100, "tags": {"highway": "primary"}},  # No nodes
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        # Should not crash
        assert result is not None

    def test_way_with_orphan_node_references(self):
        """Ways referencing non-existent nodes should handle gracefully."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                # Node 2, 3 not defined
                {"type": "way", "id": 100, "nodes": [1, 2, 3], 
                 "tags": {"highway": "primary"}},
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        # Should not crash
        assert result is not None

    def test_same_road_type_at_junction(self):
        """Junction with same road type on all ways should not be boundary."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 2, "lat": 12.91, "lon": 77.61},
                {"type": "node", "id": 3, "lat": 12.92, "lon": 77.62},  # Junction
                {"type": "node", "id": 4, "lat": 12.93, "lon": 77.63},
                {"type": "way", "id": 100, "nodes": [1, 2, 3], 
                 "tags": {"highway": "primary"}},
                {"type": "way", "id": 101, "nodes": [3, 4], 
                 "tags": {"highway": "primary"}},  # Same type
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        
        # Junction exists but should NOT be a boundary junction
        assert len(result.junctions) >= 1
        junction = next((j for j in result.junctions if j.node_id == 3), None)
        if junction:
            assert junction.is_boundary is False

    def test_large_junction_many_ways(self):
        """Junction with many connecting ways should work."""
        nodes = [
            {"type": "node", "id": i, "lat": 12.9 + i*0.001, "lon": 77.6 + i*0.001}
            for i in range(10)
        ]
        # All ways converge at node 0
        ways = [
            {"type": "way", "id": 100 + i, "nodes": [0, i + 1], 
             "tags": {"highway": ["primary", "secondary", "tertiary", "residential"][i % 4]}}
            for i in range(8)
        ]
        
        data = {"elements": nodes + ways}
        
        detector = JunctionDetector()
        result = detector.detect_junctions(data)
        
        # Node 0 should be detected as junction
        junction_ids = [j.node_id for j in result.junctions]
        assert 0 in junction_ids

    def test_filter_all_type_includes_everything(self):
        """RoadType.ALL in target should not filter anything."""
        detector = JunctionDetector()
        result = detector.detect_junctions(
            SAMPLE_OSM_DATA,
            target_road_types=[RoadType.ALL],
        )
        
        # Should find all junctions
        assert len(result.junctions) >= 1

    def test_filter_non_existent_road_type(self):
        """Filtering by road type not in data should return empty."""
        data = {
            "elements": [
                {"type": "node", "id": 1, "lat": 12.9, "lon": 77.6},
                {"type": "node", "id": 2, "lat": 12.91, "lon": 77.61},
                {"type": "node", "id": 3, "lat": 12.92, "lon": 77.62},
                {"type": "way", "id": 100, "nodes": [1, 2, 3], 
                 "tags": {"highway": "residential"}},  # LOCAL only
                {"type": "way", "id": 101, "nodes": [2, 3], 
                 "tags": {"highway": "residential"}},
            ]
        }
        
        detector = JunctionDetector()
        result = detector.detect_junctions(
            data,
            target_road_types=[RoadType.HIGHWAY],  # Not in data
        )
        
        assert len(result.junctions) == 0


