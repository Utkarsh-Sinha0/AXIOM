"""
Tests for Indian Driving Rules

Verifies left-hand traffic (LHT) rules and design adaptation.
"""

import pytest

from app.application.services.indian_driving_rules import (
    IndianDrivingRules,
    IndianJunctionAdapter,
    TrafficSide,
    TurnType,
    INDIAN_RULES,
    INDIAN_ADAPTER,
    adapt_to_india,
    get_sumo_india_config,
)


class TestIndianDrivingRules:
    """Tests for IndianDrivingRules."""

    def test_traffic_side(self):
        """India should be left-hand traffic."""
        rules = IndianDrivingRules()
        assert rules.traffic_side == TrafficSide.LEFT

    def test_roundabout_direction(self):
        """Roundabouts should be clockwise in LHT."""
        rules = IndianDrivingRules()
        assert rules.ROUNDABOUT_DIRECTION == "clockwise"

    def test_free_turn(self):
        """Left turns should be free in LHT."""
        rules = IndianDrivingRules()
        assert rules.FREE_TURN == TurnType.LEFT_TURN

    def test_protected_turn(self):
        """Right turns should be protected in LHT."""
        rules = IndianDrivingRules()
        assert rules.PROTECTED_TURN == TurnType.RIGHT_TURN

    def test_turn_conflict_levels(self):
        """Should return correct conflict levels."""
        rules = IndianDrivingRules()
        
        assert rules.get_turn_conflict_level(TurnType.LEFT_TURN) == "none"
        assert rules.get_turn_conflict_level(TurnType.THROUGH) == "minor"
        assert rules.get_turn_conflict_level(TurnType.RIGHT_TURN) == "major"
        assert rules.get_turn_conflict_level(TurnType.U_TURN) == "major"

    def test_needs_protected_phase(self):
        """Right and U-turns need protection."""
        rules = IndianDrivingRules()
        
        assert rules.needs_protected_phase(TurnType.RIGHT_TURN) is True
        assert rules.needs_protected_phase(TurnType.U_TURN) is True
        assert rules.needs_protected_phase(TurnType.LEFT_TURN) is False

    def test_convert_from_rht(self):
        """Should convert RHT movements to LHT."""
        rules = IndianDrivingRules()
        
        assert rules.convert_from_rht("N_left") == "N_right"
        assert rules.convert_from_rht("E_right") == "E_left"
        assert rules.convert_from_rht("S_through") == "S_through"


class TestIndianJunctionAdapter:
    """Tests for IndianJunctionAdapter."""

    def test_adapt_design_adds_metadata(self):
        """Should add Indian driving metadata."""
        adapter = IndianJunctionAdapter()
        
        design = {"id": "test", "source": "IRC:92"}
        adapted = adapter.adapt_design(design)
        
        assert adapted["traffic_system"] == "LHT"
        assert adapted["country"] == "India"
        assert adapted["roundabout_direction"] == "clockwise"

    def test_adapt_phases(self):
        """Should adapt signal phases."""
        adapter = IndianJunctionAdapter()
        
        design = {
            "id": "test",
            "source": "MUTCD",
            "signal_phases": [
                {"phase_id": "1", "movements": ["N_left", "S_left"], "min_green_sec": 5}
            ]
        }
        
        adapted = adapter.adapt_design(design)
        
        # Movements should be swapped
        phases = adapted["signal_phases"]
        assert "N_right" in phases[0]["movements"]
        
        # Min green should be enforced
        assert phases[0]["min_green_sec"] >= 7

    def test_adaptation_notes_for_mutcd(self):
        """Should add notes for US designs."""
        adapter = IndianJunctionAdapter()
        
        design = {"id": "test", "source": "MUTCD"}
        adapted = adapter.adapt_design(design)
        
        notes = adapted.get("india_adaptation_notes", [])
        assert any("RHT" in note for note in notes)

    def test_no_notes_for_irc(self):
        """IRC designs should not need adaptation notes."""
        adapter = IndianJunctionAdapter()
        
        design = {"id": "test", "source": "IRC:92"}
        adapted = adapter.adapt_design(design)
        
        assert "india_adaptation_notes" not in adapted

    def test_sumo_lht_config(self):
        """Should return correct SUMO config."""
        adapter = IndianJunctionAdapter()
        
        config = adapter.get_sumo_lht_config()
        
        assert config["lefthand"] is True
        assert config["rightHandTraffic"] is False
        assert config["defaultLaneWidth"] == 3.5

    def test_validate_for_india_valid(self):
        """Should validate correct designs."""
        adapter = IndianJunctionAdapter()
        
        design = {
            "signal_phases": [{"phase_id": "1", "min_green_sec": 15}],
            "dimensions": {"footprint_width_m": 50}
        }
        
        is_valid, issues = adapter.validate_for_india(design)
        assert is_valid is True

    def test_validate_for_india_invalid_green(self):
        """Should detect invalid green time."""
        adapter = IndianJunctionAdapter()
        
        design = {
            "signal_phases": [{"phase_id": "1", "min_green_sec": 3}]
        }
        
        is_valid, issues = adapter.validate_for_india(design)
        assert is_valid is False
        assert any("green" in issue.lower() for issue in issues)


class TestConvenienceFunctions:
    """Tests for module convenience functions."""

    def test_adapt_to_india(self):
        """Should adapt design to India."""
        design = {"id": "test", "source": "NACTO"}
        adapted = adapt_to_india(design)
        
        assert adapted["traffic_system"] == "LHT"

    def test_get_sumo_india_config(self):
        """Should get SUMO config."""
        config = get_sumo_india_config()
        
        assert config["lefthand"] is True

    def test_singleton_instances(self):
        """Singleton instances should be available."""
        assert INDIAN_RULES is not None
        assert INDIAN_ADAPTER is not None

