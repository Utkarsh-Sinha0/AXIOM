"""
Tests for SUMO Network Builder

Sprint 4 Task S4-T2: Verify OSM to SUMO network conversion.
"""

import os
import pytest
import tempfile
import xml.etree.ElementTree as ET

from app.sumo.network_builder import (
    NetworkBuilder,
    NetworkConfig,
    NetworkResult,
    EdgeType,
)


class TestNetworkConfig:
    """Tests for NetworkConfig."""

    def test_default_config(self):
        """Should create default configuration."""
        config = NetworkConfig()
        assert config.join_junctions is True
        assert config.tls_guess is True
        assert config.junction_radius == 20.0

    def test_custom_config(self):
        """Should accept custom values."""
        config = NetworkConfig(
            junction_radius=30.0,
            tls_join=False,
        )
        assert config.junction_radius == 30.0
        assert config.tls_join is False


class TestNetworkBuilder:
    """Tests for NetworkBuilder."""

    def test_initialization(self):
        """Should initialize with default SUMO path."""
        builder = NetworkBuilder()
        assert builder.sumo_home is not None

    def test_command_building(self):
        """Should build correct netconvert command."""
        builder = NetworkBuilder()
        config = NetworkConfig(
            join_junctions=True,
            tls_guess=True,
        )
        
        cmd = builder._build_command(
            "input.osm",
            "output.net.xml",
            config,
        )
        
        assert "--osm-files" in cmd
        assert "input.osm" in cmd
        assert "--output-file" in cmd
        assert "--junctions.join" in cmd
        assert "--tls.guess-signals" in cmd

    def test_edge_type_filtering(self):
        """Command should include edge type filters."""
        builder = NetworkBuilder()
        config = NetworkConfig(
            keep_edges_by_type=["highway.primary", "highway.secondary"],
        )
        
        cmd = builder._build_command("in.osm", "out.net.xml", config)
        
        assert "--keep-edges.by-type" in cmd


class TestTypeMapGeneration:
    """Tests for type map generation."""

    def test_generate_type_map(self):
        """Should generate valid type map XML."""
        builder = NetworkBuilder()
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False) as f:
            output_path = f.name
        
        try:
            result = builder.generate_type_map(output_path)
            assert result is True
            
            # Verify XML structure
            tree = ET.parse(output_path)
            root = tree.getroot()
            
            types = root.findall(".//type")
            assert len(types) > 0
            
            # Check motorway type
            motorway = [t for t in types if t.get("id") == "highway.motorway"]
            assert len(motorway) == 1
            
        finally:
            os.unlink(output_path)


class TestNetworkStats:
    """Tests for network statistics parsing."""

    def test_parse_empty_file(self):
        """Should handle missing file gracefully."""
        builder = NetworkBuilder()
        stats = builder._parse_network_stats("nonexistent.xml")
        
        assert stats["nodes"] == 0
        assert stats["edges"] == 0

    def test_parse_minimal_network(self):
        """Should parse minimal network XML."""
        builder = NetworkBuilder()
        
        # Create minimal network XML
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
        <net>
            <edge id="e1"/>
            <edge id="e2"/>
            <junction id="j1"/>
        </net>
        """
        
        with tempfile.NamedTemporaryFile(suffix=".xml", delete=False, mode="w") as f:
            f.write(xml_content)
            temp_path = f.name
        
        try:
            stats = builder._parse_network_stats(temp_path)
            assert stats["edges"] == 2
            assert stats["junctions"] == 1
        finally:
            os.unlink(temp_path)
