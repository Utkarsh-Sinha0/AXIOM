"""
Tests for Pedestrian and NMT Model

Sprint 3 Task S3-T2: Verify pedestrian crossing and NMT analysis.
"""

import pytest

from app.pedestrian_model import (
    PedestrianModel,
    NMTModel,
    PedestrianParameters,
    NMTParameters,
    CrossingType,
    PedestrianLOS,
)


class TestCrossingTimeCalculation:
    """Tests for minimum crossing time."""

    def test_crossing_time_basic(self):
        """Should calculate crossing time correctly."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=3.0,
            crossing_length_m=12.0,  # 12m road width
            pedestrian_volume_pph=100,
            vehicle_volume_vph=500,
            crossing_type=CrossingType.SIGNALIZED,
            pedestrian_green_sec=20,
            walking_speed_mps=1.2,
            reaction_time_sec=3.0,
        )
        
        result = model.analyze_crossing(params)
        
        # 12m / 1.2 m/s = 10s + 3s reaction = 13s
        assert result.min_crossing_time_sec == pytest.approx(13.0, rel=0.1)


class TestSignalizedCrossing:
    """Tests for signalized pedestrian crossings."""

    def test_adequate_green_time(self):
        """Adequate green time should yield good LOS."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=3.0,
            crossing_length_m=10.0,
            pedestrian_volume_pph=50,
            vehicle_volume_vph=500,
            crossing_type=CrossingType.SIGNALIZED,
            pedestrian_green_sec=25,
            cycle_time_sec=60,
        )
        
        result = model.analyze_crossing(params)
        
        assert result.los_grade in [PedestrianLOS.A, PedestrianLOS.B, PedestrianLOS.C]

    def test_inadequate_green_time(self):
        """Short green time should trigger recommendation."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=2.0,
            crossing_length_m=15.0,  # Wide road
            pedestrian_volume_pph=100,
            vehicle_volume_vph=800,
            crossing_type=CrossingType.SIGNALIZED,
            pedestrian_green_sec=10,  # Too short
            cycle_time_sec=90,
        )
        
        result = model.analyze_crossing(params)
        
        # Should recommend increasing green
        assert any("Increase pedestrian green" in r for r in result.recommendations)


class TestUnsignalizedCrossing:
    """Tests for unsignalized crossings."""

    def test_high_traffic_delay(self):
        """High traffic should cause significant pedestrian delay."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=2.0,
            crossing_length_m=8.0,
            pedestrian_volume_pph=50,
            vehicle_volume_vph=1500,  # High traffic
            crossing_type=CrossingType.UNSIGNALIZED,
        )
        
        result = model.analyze_crossing(params)
        
        assert result.pedestrian_delay_sec > 20
        # Should recommend signalization
        assert any("signaliz" in r.lower() for r in result.recommendations)

    def test_low_traffic_acceptable_delay(self):
        """Low traffic should have acceptable delay."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=2.0,
            crossing_length_m=6.0,
            pedestrian_volume_pph=30,
            vehicle_volume_vph=200,  # Low traffic
            crossing_type=CrossingType.UNSIGNALIZED,
        )
        
        result = model.analyze_crossing(params)
        
        assert result.pedestrian_delay_sec < 30


class TestGradeSeparated:
    """Tests for grade-separated crossings."""

    def test_no_conflicts(self):
        """Grade-separated should have zero conflicts."""
        model = PedestrianModel()
        params = PedestrianParameters(
            crossing_width_m=3.0,
            crossing_length_m=10.0,
            pedestrian_volume_pph=500,
            vehicle_volume_vph=2000,
            crossing_type=CrossingType.GRADE_SEPARATED,
        )
        
        result = model.analyze_crossing(params)
        
        assert result.conflict_rate == 0.0
        assert result.vehicle_delay_sec == 0.0
        assert result.los_grade == PedestrianLOS.A


class TestNMTModel:
    """Tests for Non-Motorized Traffic analysis."""

    def test_shared_lane_friction(self):
        """Shared lane should cause friction."""
        model = NMTModel()
        nmt_params = NMTParameters(
            nmt_volume_vph=300,
            nmt_speed_kmph=15,
            shared_lane=True,
        )
        
        result = model.analyze_nmt_flow(nmt_params, vehicle_volume_vph=1000)
        
        assert result.friction_factor > 0
        assert result.conflict_rate > 0

    def test_separated_lane_low_friction(self):
        """Separated NMT lane should have low friction."""
        model = NMTModel()
        nmt_params = NMTParameters(
            nmt_volume_vph=500,
            nmt_speed_kmph=15,
            shared_lane=False,
        )
        
        result = model.analyze_nmt_flow(nmt_params, vehicle_volume_vph=1000)
        
        # Minimal friction
        assert result.friction_factor <= 0.1

    def test_high_nmt_triggers_recommendation(self):
        """High NMT in shared lane should recommend separation."""
        model = NMTModel()
        nmt_params = NMTParameters(
            nmt_volume_vph=800,
            nmt_speed_kmph=12,
            shared_lane=True,
        )
        
        result = model.analyze_nmt_flow(nmt_params, vehicle_volume_vph=600)
        
        # Should have recommendations
        assert len(result.recommendations) > 0
