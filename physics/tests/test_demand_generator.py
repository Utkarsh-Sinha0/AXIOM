"""
Tests for SUMO Demand Generator

Sprint 4 Task S4-T3: Verify route file generation.
"""

import os
import pytest
import tempfile
import xml.etree.ElementTree as ET

from app.sumo.demand_generator import (
    DemandGenerator,
    DemandConfig,
    ODPair,
    VehicleType,
    VehicleClass,
)


class TestODPair:
    """Tests for ODPair dataclass."""

    def test_create_od_pair(self):
        """Should create valid O-D pair."""
        od = ODPair(
            origin_edge="e1",
            destination_edge="e2",
            vehicle_count=100,
        )
        assert od.origin_edge == "e1"
        assert od.vehicle_count == 100
        assert od.start_time == 0.0
        assert od.end_time == 3600.0


class TestVehicleType:
    """Tests for VehicleType dataclass."""

    def test_create_vehicle_type(self):
        """Should create vehicle type with defaults."""
        vtype = VehicleType(
            id="car",
            vclass=VehicleClass.PASSENGER,
        )
        assert vtype.id == "car"
        assert vtype.length == 5.0
        assert vtype.max_speed == 50.0


class TestDemandGenerator:
    """Tests for DemandGenerator."""

    def test_initialization(self):
        """Should initialize with seed."""
        gen = DemandGenerator(random_seed=123)
        assert gen.random_seed == 123

    def test_generate_routes_basic(self):
        """Should generate valid route file."""
        gen = DemandGenerator()
        
        od_pairs = [
            ODPair("e1", "e2", 10),
            ODPair("e3", "e4", 5),
        ]
        
        with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as f:
            output_path = f.name
        
        try:
            result = gen.generate_routes(od_pairs, output_path)
            
            assert result.success is True
            assert result.trip_count == 15
            assert os.path.exists(output_path)
            
            # Verify XML structure
            tree = ET.parse(output_path)
            root = tree.getroot()
            
            trips = root.findall(".//trip")
            assert len(trips) == 15
            
        finally:
            os.unlink(output_path)

    def test_generate_with_custom_types(self):
        """Should include custom vehicle types."""
        gen = DemandGenerator()
        
        custom_types = [
            VehicleType("heavy_truck", VehicleClass.TRUCK, length=15.0),
        ]
        
        od_pairs = [ODPair("e1", "e2", 5)]
        
        with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as f:
            output_path = f.name
        
        try:
            result = gen.generate_routes(
                od_pairs,
                output_path,
                vehicle_types=custom_types,
            )
            
            assert result.success is True
            assert result.vehicle_types_defined == 1
            
            # Check vType in XML
            tree = ET.parse(output_path)
            root = tree.getroot()
            
            vtypes = root.findall(".//vType")
            assert any(v.get("id") == "heavy_truck" for v in vtypes)
            
        finally:
            os.unlink(output_path)

    def test_trip_departure_times(self):
        """Trips should have departure times within window."""
        gen = DemandGenerator(random_seed=42)
        
        od_pairs = [
            ODPair("e1", "e2", 20, start_time=100.0, end_time=200.0),
        ]
        
        with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as f:
            output_path = f.name
        
        try:
            result = gen.generate_routes(od_pairs, output_path)
            
            tree = ET.parse(output_path)
            root = tree.getroot()
            
            for trip in root.findall(".//trip"):
                depart = float(trip.get("depart"))
                assert 100.0 <= depart <= 200.0
                
        finally:
            os.unlink(output_path)

    def test_apply_vehicle_mix(self):
        """Should assign vehicle types based on mix."""
        gen = DemandGenerator(random_seed=42)

        od_pairs = [ODPair("e1", "e2", 10)]
        with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as f:
            output_path = f.name

        try:
            result = gen.generate_routes(od_pairs, output_path)
            assert result.success is True

            counts = gen.apply_vehicle_mix(
                output_path,
                {"moto": 0.6, "auto": 0.4},
            )
            assert sum(counts.values()) == 10

            tree = ET.parse(output_path)
            root = tree.getroot()
            trip_types = {t.get("type") for t in root.findall(".//trip")}
            assert trip_types.issubset({"moto", "auto"})
        finally:
            os.unlink(output_path)


class TestODMatrix:
    """Tests for O-D matrix conversion."""

    def test_create_from_matrix(self):
        """Should create routes from O-D matrix."""
        gen = DemandGenerator()
        
        zones = ["e1", "e2", "e3"]
        volumes = [
            [0, 10, 5],
            [8, 0, 3],
            [4, 6, 0],
        ]
        
        with tempfile.NamedTemporaryFile(suffix=".rou.xml", delete=False) as f:
            output_path = f.name
        
        try:
            result = gen.create_od_matrix(zones, volumes, output_path)
            
            assert result.success is True
            # Total non-diagonal elements: 10+5+8+3+4+6 = 36
            assert result.trip_count == 36
            
        finally:
            os.unlink(output_path)


class TestEdgeExtraction:
    """Tests for edge extraction from network."""

    def test_extract_edges(self):
        """Should extract edge IDs from network file."""
        gen = DemandGenerator()
        
        # Create minimal network
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
        <net>
            <edge id="e1"/>
            <edge id="e2"/>
            <edge id=":internal"/>
        </net>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(xml_content)
            net_path = f.name
        
        try:
            edges = gen._get_edges_from_network(net_path)
            
            # Should exclude internal edges
            assert "e1" in edges
            assert "e2" in edges
            assert ":internal" not in edges
            
        finally:
            os.unlink(net_path)
