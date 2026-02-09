"""
Tests for geometry generators (DDI, Turbo, Signal).
"""

import pytest
from app.application.services.geometry.ddi_generator import DDIGenerator, DDIConfig
from app.application.services.geometry.turbo_generator import TurboRoundaboutGenerator, TurboConfig
from app.application.services.geometry.signal_generator import SignalDiagramGenerator, SignalPhase


class TestDDIGenerator:
    """Test DDI Generator."""
    
    def test_generate_basic_ddi(self):
        """Test generating a basic DDI."""
        gen = DDIGenerator()
        result = gen.generate(
            lane_count=4,
            crossing_angle=30,
            weaving_length_m=200,
        )
        
        assert result.success is True
        assert "<svg" in result.svg
        assert "</svg>" in result.svg
    
    def test_ddi_metadata(self):
        """Test DDI returns correct metadata."""
        gen = DDIGenerator()
        result = gen.generate(lane_count=4)
        
        assert result.metadata["type"] == "DDI"
        assert result.metadata["lane_count"] == 4
        assert result.metadata["conflict_points"] == 14
    
    def test_ddi_with_dimensions(self):
        """Test DDI includes dimensions when requested."""
        gen = DDIGenerator()
        result = gen.generate(include_dimensions=True)
        
        assert "200m" in result.svg or "weaving" in result.svg.lower()
    
    def test_ddi_without_dimensions(self):
        """Test DDI can exclude dimensions."""
        gen = DDIGenerator()
        result = gen.generate(include_dimensions=False)
        
        assert result.success is True
    
    def test_ddi_different_lane_counts(self):
        """Test DDI with different lane counts."""
        gen = DDIGenerator()
        
        for lanes in [4, 6, 8]:
            result = gen.generate(lane_count=lanes)
            assert result.success is True
            assert result.metadata["lane_count"] == lanes
    
    def test_ddi_crossing_angles(self):
        """Test DDI with different crossing angles."""
        gen = DDIGenerator()
        
        for angle in [20, 30, 45]:
            result = gen.generate(crossing_angle=angle)
            assert result.success is True
            assert result.metadata["crossing_angle_deg"] == angle


class TestTurboRoundaboutGenerator:
    """Test Turbo Roundabout Generator."""
    
    def test_generate_basic_turbo(self):
        """Test generating a basic turbo roundabout."""
        gen = TurboRoundaboutGenerator()
        result = gen.generate(
            inner_radius_m=25,
            lane_width_m=4.5,
            entry_count=4,
        )
        
        assert result.success is True
        assert "<svg" in result.svg
        assert "</svg>" in result.svg
    
    def test_turbo_metadata(self):
        """Test turbo returns correct metadata."""
        gen = TurboRoundaboutGenerator()
        result = gen.generate(inner_radius_m=25, entry_count=4)
        
        assert result.metadata["type"] == "TURBO"
        assert result.metadata["inner_radius_m"] == 25
        assert result.metadata["entry_count"] == 4
    
    def test_turbo_3_way(self):
        """Test 3-way turbo roundabout."""
        gen = TurboRoundaboutGenerator()
        result = gen.generate(entry_count=3)
        
        assert result.success is True
        assert result.metadata["entry_count"] == 3
    
    def test_turbo_5_way(self):
        """Test 5-way turbo roundabout."""
        gen = TurboRoundaboutGenerator()
        result = gen.generate(entry_count=5)
        
        assert result.success is True
        assert result.metadata["entry_count"] == 5
    
    def test_turbo_invalid_entry_count(self):
        """Test invalid entry count returns error."""
        gen = TurboRoundaboutGenerator()
        
        result = gen.generate(entry_count=2)
        assert result.success is False
        assert "entry_count" in result.error.lower()
        
        result = gen.generate(entry_count=6)
        assert result.success is False
    
    def test_turbo_different_radii(self):
        """Test turbo with different inner radii."""
        gen = TurboRoundaboutGenerator()
        
        for radius in [20, 25, 30, 35]:
            result = gen.generate(inner_radius_m=radius)
            assert result.success is True
            assert result.metadata["inner_radius_m"] == radius


class TestSignalDiagramGenerator:
    """Test Signal Diagram Generator."""
    
    def test_generate_basic_signal(self):
        """Test generating a basic signal diagram."""
        gen = SignalDiagramGenerator()
        result = gen.generate(cycle_time_sec=90)
        
        assert result.success is True
        assert "<svg" in result.svg
        assert "</svg>" in result.svg
    
    def test_signal_with_phases(self):
        """Test signal with explicit phases."""
        gen = SignalDiagramGenerator()
        
        phases = [
            {"name": "Phase 1", "duration_sec": 30, "movements": ["N-S", "S-N"]},
            {"name": "Phase 2", "duration_sec": 25, "movements": ["E-W", "W-E"]},
        ]
        
        result = gen.generate(phases=phases, cycle_time_sec=90)
        
        assert result.success is True
        assert "Phase 1" in result.svg
        assert "Phase 2" in result.svg
    
    def test_signal_metadata(self):
        """Test signal returns correct metadata."""
        gen = SignalDiagramGenerator()
        result = gen.generate(cycle_time_sec=90)
        
        assert result.metadata["type"] == "SIGNAL"
        assert result.metadata["cycle_time_sec"] == 90
        assert "phase_count" in result.metadata
    
    def test_signal_invalid_phase_duration(self):
        """Test signal with phases exceeding cycle time."""
        gen = SignalDiagramGenerator()
        
        phases = [
            {"name": "Phase 1", "duration_sec": 60, "movements": ["N-S"]},
            {"name": "Phase 2", "duration_sec": 60, "movements": ["E-W"]},
        ]
        
        result = gen.generate(phases=phases, cycle_time_sec=90)
        
        assert result.success is False
        assert "duration" in result.error.lower() or "exceeds" in result.error.lower()
    
    def test_signal_phase_object(self):
        """Test signal with SignalPhase objects."""
        gen = SignalDiagramGenerator()
        
        phases = [
            SignalPhase(
                name="Phase 1",
                duration_sec=30,
                movements=["N-S", "S-N"],
                pedestrian=True,
            ),
            SignalPhase(
                name="Phase 2",
                duration_sec=25,
                movements=["E-W", "W-E"],
                protected_left=True,
            ),
        ]
        
        result = gen.generate(phases=phases, cycle_time_sec=90)
        
        assert result.success is True
    
    def test_signal_default_phases(self):
        """Test signal with default phases."""
        gen = SignalDiagramGenerator()
        result = gen.generate()
        
        assert result.success is True
        assert result.metadata["phase_count"] >= 2

