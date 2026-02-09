"""
Tests for IRC:106 Compliance Checker.
"""

import pytest
from app.application.services.compliance.irc106 import (
    IRC106Checker,
    IRC106Rule,
    ViolationSeverity,
)


class TestIRC106LaneWidth:
    """Test lane width compliance checks."""
    
    def test_valid_primary_lane_width(self):
        """Lane width 3.5m passes for primary road."""
        checker = IRC106Checker()
        result = checker.check_lane_width(lane_width_m=3.5, highway_type="primary")
        
        assert result.passed is True
        assert result.rule == IRC106Rule.LANE_WIDTH
    
    def test_invalid_primary_lane_width(self):
        """Lane width 3.2m fails for primary road."""
        checker = IRC106Checker()
        result = checker.check_lane_width(lane_width_m=3.2, highway_type="primary")
        
        assert result.passed is False
        assert "3.5m minimum" in result.message
        assert result.severity == ViolationSeverity.HIGH
    
    def test_secondary_road_requirement(self):
        """Secondary roads have 3.25m minimum."""
        checker = IRC106Checker()
        
        # Should pass at 3.25m
        result = checker.check_lane_width(lane_width_m=3.25, highway_type="secondary")
        assert result.passed is True
        
        # Should fail at 3.0m
        result = checker.check_lane_width(lane_width_m=3.0, highway_type="secondary")
        assert result.passed is False
    
    def test_tertiary_road_requirement(self):
        """Tertiary roads have 3.0m minimum."""
        checker = IRC106Checker()
        
        result = checker.check_lane_width(lane_width_m=3.0, highway_type="tertiary")
        assert result.passed is True
        
        result = checker.check_lane_width(lane_width_m=2.8, highway_type="tertiary")
        assert result.passed is False


class TestIRC106WeavingLength:
    """Test weaving length compliance checks."""
    
    def test_valid_weaving_length_low_capacity(self):
        """Valid weaving length for < 1500 vph."""
        checker = IRC106Checker()
        result = checker.check_weaving_length(length_m=80, capacity_vph=1200)
        
        assert result.passed is True
        assert result.required_value == 75
    
    def test_invalid_weaving_length_high_capacity(self):
        """Invalid weaving length for > 3000 vph."""
        checker = IRC106Checker()
        result = checker.check_weaving_length(length_m=100, capacity_vph=3500)
        
        assert result.passed is False
        assert result.required_value >= 175
    
    def test_valid_weaving_length_high_capacity(self):
        """Valid weaving length for high capacity."""
        checker = IRC106Checker()
        result = checker.check_weaving_length(length_m=200, capacity_vph=3500)
        
        assert result.passed is True


class TestIRC106CornerRadius:
    """Test corner radius compliance checks."""
    
    def test_valid_arterial_corner_radius(self):
        """Valid corner radius for arterial-arterial."""
        checker = IRC106Checker()
        result = checker.check_corner_radius(
            radius_m=15,
            intersection_type="arterial-arterial",
        )
        
        assert result.passed is True
    
    def test_invalid_corner_radius(self):
        """Invalid corner radius."""
        checker = IRC106Checker()
        result = checker.check_corner_radius(
            radius_m=10,
            intersection_type="arterial-arterial",
        )
        
        assert result.passed is False
        assert result.required_value == 15.0
    
    def test_corner_radius_with_truck_turning(self):
        """Truck turning adds 3m to requirement."""
        checker = IRC106Checker()
        
        # Without trucks: 10m passes for collector-collector
        result = checker.check_corner_radius(
            radius_m=10,
            intersection_type="collector-collector",
            has_truck_turning=False,
        )
        assert result.passed is True
        
        # With trucks: needs 13m
        result = checker.check_corner_radius(
            radius_m=10,
            intersection_type="collector-collector",
            has_truck_turning=True,
        )
        assert result.passed is False


class TestIRC106SightDistance:
    """Test sight distance compliance checks."""
    
    def test_valid_sight_distance_50kmh(self):
        """Valid sight distance for 50 km/h."""
        checker = IRC106Checker()
        result = checker.check_sight_distance(
            sight_distance_m=100,
            design_speed_kmh=50,
        )
        
        assert result.passed is True
    
    def test_invalid_sight_distance_70kmh(self):
        """Invalid sight distance for 70 km/h."""
        checker = IRC106Checker()
        result = checker.check_sight_distance(
            sight_distance_m=100,
            design_speed_kmh=70,
        )
        
        assert result.passed is False
        assert result.required_value == 175
        assert result.severity == ViolationSeverity.CRITICAL


class TestIRC106MedianWidth:
    """Test median width compliance checks."""
    
    def test_valid_arterial_median(self):
        """Valid median width for arterial."""
        checker = IRC106Checker()
        result = checker.check_median_width(
            median_width_m=3.5,
            road_type="arterial",
        )
        
        assert result.passed is True
    
    def test_invalid_median_for_u_turn(self):
        """Invalid median for U-turn."""
        checker = IRC106Checker()
        result = checker.check_median_width(
            median_width_m=4.0,
            road_type="arterial",
            allows_u_turn=True,
        )
        
        assert result.passed is False
        assert result.required_value == 6.0


class TestIRC106RunAllChecks:
    """Test running all checks together."""
    
    def test_run_all_checks(self):
        """Test running all applicable checks."""
        checker = IRC106Checker()
        
        junction_data = {
            "lane_width_m": 3.5,
            "highway_type": "primary",
            "weaving_length_m": 150,
            "capacity_vph": 3000,
            "corner_radius_m": 12,
            "intersection_type": "arterial-collector",
        }
        
        results = checker.run_all_checks(junction_data)
        
        assert len(results) > 0
        # Lane width should pass
        lane_result = next(r for r in results if r.rule == IRC106Rule.LANE_WIDTH)
        assert lane_result.passed is True
    
    def test_results_accumulated(self):
        """Test that results are accumulated."""
        checker = IRC106Checker()
        
        checker.check_lane_width(3.5, "primary")
        checker.check_lane_width(3.0, "secondary")
        
        results = checker.get_all_results()
        assert len(results) == 2
    
    def test_clear_results(self):
        """Test clearing accumulated results."""
        checker = IRC106Checker()
        
        checker.check_lane_width(3.5, "primary")
        checker.clear_results()
        
        results = checker.get_all_results()
        assert len(results) == 0

