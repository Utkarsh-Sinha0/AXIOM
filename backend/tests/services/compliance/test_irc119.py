"""
Tests for IRC:119 Compliance Checker.
"""

import pytest
from app.application.services.compliance.irc119 import (
    IRC119Checker,
    IRC119Rule,
    ViolationSeverity,
)


class TestIRC119CycleTime:
    """Test cycle time compliance checks."""
    
    def test_valid_cycle_time(self):
        """Cycle time 90s is within range."""
        checker = IRC119Checker()
        result = checker.check_cycle_time(cycle_time_sec=90)
        
        assert result.passed is True
        assert result.rule == IRC119Rule.CYCLE_TIME
    
    def test_cycle_time_too_short(self):
        """Cycle time 45s is below minimum."""
        checker = IRC119Checker()
        result = checker.check_cycle_time(cycle_time_sec=45)
        
        assert result.passed is False
        assert "60" in result.message
    
    def test_cycle_time_too_long(self):
        """Cycle time 150s exceeds maximum."""
        checker = IRC119Checker()
        result = checker.check_cycle_time(cycle_time_sec=150)
        
        assert result.passed is False
        assert "120" in result.message
    
    def test_cycle_time_boundary(self):
        """Test boundary values."""
        checker = IRC119Checker()
        
        # At minimum
        result = checker.check_cycle_time(cycle_time_sec=60)
        assert result.passed is True
        
        # At maximum
        result = checker.check_cycle_time(cycle_time_sec=120)
        assert result.passed is True


class TestIRC119MinimumGreen:
    """Test minimum green time compliance checks."""
    
    def test_valid_green_time_50kmh(self):
        """Valid green time for 50 km/h approach."""
        checker = IRC119Checker()
        result = checker.check_minimum_green(
            green_time_sec=15,
            approach_speed_kmh=50,
            phase_name="Phase 1",
        )
        
        assert result.passed is True
    
    def test_invalid_green_time_50kmh(self):
        """Invalid green time for 50 km/h approach."""
        checker = IRC119Checker()
        result = checker.check_minimum_green(
            green_time_sec=10,
            approach_speed_kmh=50,
            phase_name="Phase 1",
        )
        
        assert result.passed is False
        assert result.required_value == 15
        assert result.severity == ViolationSeverity.HIGH
    
    def test_green_time_different_speeds(self):
        """Test green time requirements for different speeds."""
        checker = IRC119Checker()
        
        # 30 km/h needs 10s
        result = checker.check_minimum_green(10, 30)
        assert result.passed is True
        
        # 70 km/h needs 20s
        result = checker.check_minimum_green(18, 70)
        assert result.passed is False


class TestIRC119YellowInterval:
    """Test yellow interval compliance checks."""
    
    def test_valid_yellow_40kmh(self):
        """Valid yellow interval for ≤40 km/h."""
        checker = IRC119Checker()
        result = checker.check_yellow_interval(
            yellow_time_sec=3,
            approach_speed_kmh=40,
        )
        
        assert result.passed is True
    
    def test_invalid_yellow_60kmh(self):
        """Invalid yellow interval for 60 km/h."""
        checker = IRC119Checker()
        result = checker.check_yellow_interval(
            yellow_time_sec=3,
            approach_speed_kmh=60,
        )
        
        assert result.passed is False
        assert result.required_value == 4


class TestIRC119AllRedClearance:
    """Test all-red clearance compliance checks."""
    
    def test_valid_all_red(self):
        """Valid all-red for 20m intersection."""
        checker = IRC119Checker()
        # 20m / 8 m/s + 1s reaction = 3.5s, rounded = 4s required
        result = checker.check_all_red_clearance(
            all_red_sec=4,
            intersection_width_m=20,
        )
        
        assert result.passed is True
    
    def test_invalid_all_red(self):
        """Invalid all-red for wide intersection."""
        checker = IRC119Checker()
        result = checker.check_all_red_clearance(
            all_red_sec=2,
            intersection_width_m=40,
        )
        
        assert result.passed is False
        assert result.severity == ViolationSeverity.CRITICAL


class TestIRC119PedestrianTiming:
    """Test pedestrian timing compliance checks."""
    
    def test_valid_walk_time(self):
        """Valid pedestrian walk time."""
        checker = IRC119Checker()
        result = checker.check_pedestrian_walk_time(walk_time_sec=7)
        
        assert result.passed is True
    
    def test_invalid_walk_time(self):
        """Invalid pedestrian walk time."""
        checker = IRC119Checker()
        result = checker.check_pedestrian_walk_time(walk_time_sec=5)
        
        assert result.passed is False
    
    def test_valid_ped_clearance(self):
        """Valid pedestrian clearance for 15m crossing."""
        checker = IRC119Checker()
        result = checker.check_pedestrian_clearance(
            clearance_time_sec=15,
            crossing_distance_m=15,
        )
        
        assert result.passed is True
    
    def test_invalid_ped_clearance(self):
        """Invalid pedestrian clearance for 20m crossing."""
        checker = IRC119Checker()
        result = checker.check_pedestrian_clearance(
            clearance_time_sec=10,
            crossing_distance_m=20,
        )
        
        assert result.passed is False
        assert result.severity == ViolationSeverity.CRITICAL


class TestIRC119LeftTurnPhase:
    """Test protected left turn phase requirements."""
    
    def test_protected_left_warranted_and_provided(self):
        """Protected left warranted and provided."""
        checker = IRC119Checker()
        result = checker.check_left_turn_phase(
            left_turn_volume_vph=150,
            opposing_volume_vph=800,
            has_protected_phase=True,
        )
        
        assert result.passed is True
    
    def test_protected_left_warranted_not_provided(self):
        """Protected left warranted but not provided."""
        checker = IRC119Checker()
        result = checker.check_left_turn_phase(
            left_turn_volume_vph=150,
            opposing_volume_vph=800,
            has_protected_phase=False,
        )
        
        assert result.passed is False
        assert result.severity == ViolationSeverity.HIGH
    
    def test_protected_left_not_warranted(self):
        """Protected left not warranted - low volumes."""
        checker = IRC119Checker()
        result = checker.check_left_turn_phase(
            left_turn_volume_vph=50,
            opposing_volume_vph=500,
            has_protected_phase=False,
        )
        
        assert result.passed is True


class TestIRC119RunAllChecks:
    """Test running all checks together."""
    
    def test_run_all_checks(self):
        """Test running all applicable checks."""
        checker = IRC119Checker()
        
        signal_data = {
            "cycle_time_sec": 90,
            "approach_speed_kmh": 50,
            "yellow_time_sec": 3,
            "all_red_sec": 2,
            "intersection_width_m": 20,
            "phases": [
                {"name": "Phase 1", "duration_sec": 30, "green_time_sec": 25},
                {"name": "Phase 2", "duration_sec": 25, "green_time_sec": 20},
            ],
        }
        
        results = checker.run_all_checks(signal_data)
        
        assert len(results) > 0
        # Cycle time should pass
        cycle_result = next(r for r in results if r.rule == IRC119Rule.CYCLE_TIME)
        assert cycle_result.passed is True

