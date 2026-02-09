"""
Tests for Optimization Parameters

Sprint 5 Task S5-T1 verification.
"""

import pytest

from app.sumo.optimization.parameters import (
    OptimizationParameters,
    ParameterBounds,
    PhaseConfig,
    ApproachConfig,
    TurnLaneType,
)


class TestParameterBounds:
    """Tests for ParameterBounds."""

    def test_default_bounds(self):
        """Default bounds should be valid."""
        bounds = ParameterBounds()
        assert bounds.validate() is True

    def test_invalid_cycle_bounds(self):
        """Invalid cycle bounds should fail validation."""
        bounds = ParameterBounds(cycle_time_min=180, cycle_time_max=60)
        assert bounds.validate() is False

    def test_invalid_split_bounds(self):
        """Invalid split bounds should fail validation."""
        bounds = ParameterBounds(green_split_min=0.8, green_split_max=0.2)
        assert bounds.validate() is False


class TestPhaseConfig:
    """Tests for PhaseConfig."""

    def test_green_time_calculation(self):
        """Should calculate green time correctly."""
        phase = PhaseConfig("NS", 0.5, min_green_sec=10, yellow_sec=3, all_red_sec=2)
        
        # 90s cycle - 3 yellow - 2 all-red = 85s available
        # 0.5 * 85 = 42.5s
        green = phase.get_green_time(90)
        assert green == pytest.approx(42.5, rel=0.1)

    def test_minimum_green_enforced(self):
        """Should enforce minimum green time."""
        phase = PhaseConfig("NS", 0.1, min_green_sec=15)
        green = phase.get_green_time(60)
        assert green >= 15


class TestApproachConfig:
    """Tests for ApproachConfig."""

    def test_total_lanes(self):
        """Should calculate total lanes correctly."""
        approach = ApproachConfig("N", 4, left_turn_lane=True, right_turn_lane=True, through_lanes=2)
        assert approach.total_lanes() == 4


class TestOptimizationParameters:
    """Tests for OptimizationParameters."""

    def test_default_parameters(self):
        """Default parameters should be valid."""
        params = OptimizationParameters.default()
        
        assert params.cycle_time_sec == 90
        assert len(params.phases) == 2
        assert len(params.approaches) == 4

    def test_random_parameters(self):
        """Random parameters should be within bounds."""
        bounds = ParameterBounds()
        params = OptimizationParameters.random(bounds)
        
        assert bounds.cycle_time_min <= params.cycle_time_sec <= bounds.cycle_time_max
        
        for phase in params.phases:
            # Each split should be within bounds (or close due to normalization)
            assert 0 <= phase.green_split <= 1

    def test_encode_decode_roundtrip(self):
        """Encode/decode should preserve parameters."""
        original = OptimizationParameters.default()
        
        encoded = original.encode()
        decoded = OptimizationParameters.decode(encoded)
        
        assert decoded.cycle_time_sec == original.cycle_time_sec
        assert len(decoded.phases) == len(original.phases)

    def test_validation_valid(self):
        """Valid parameters should pass validation."""
        params = OptimizationParameters.default()
        is_valid, errors = params.validate()
        
        assert is_valid is True
        assert len(errors) == 0

    def test_validation_invalid_cycle(self):
        """Invalid cycle time should fail validation."""
        params = OptimizationParameters(cycle_time_sec=200)
        is_valid, errors = params.validate()
        
        assert is_valid is False
        assert any("Cycle time" in e for e in errors)

    def test_validation_invalid_splits(self):
        """Splits not summing to 1 should fail."""
        params = OptimizationParameters(
            phases=[PhaseConfig("NS", 0.3), PhaseConfig("EW", 0.3)]
        )
        is_valid, errors = params.validate()
        
        assert is_valid is False
        assert any("splits sum" in e for e in errors)

    def test_sumo_config_generation(self):
        """Should generate valid SUMO config."""
        params = OptimizationParameters.default()
        config = params.to_sumo_config()
        
        assert "tls" in config
        assert "lanes" in config
        assert len(config["tls"]["phases"]) > 0
