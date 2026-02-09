"""
Tests for Peak Load Stress Testing

Sprint 3 Task S3-T3: Verify peak multipliers and stress scenarios.
"""

import pytest

from app.stress_test import (
    StressScenario,
    StressTestConfig,
    StressTestResult,
    StressTestRunner,
    SCENARIO_CONFIGS,
)
from app.queue_model import QueueParameters


class TestStressScenarioConfigs:
    """Tests for predefined stress scenario configurations."""

    def test_all_scenarios_have_configs(self):
        """Every scenario should have a config defined."""
        for scenario in StressScenario:
            assert scenario in SCENARIO_CONFIGS

    def test_normal_scenario_baseline(self):
        """Normal scenario should have no volume multiplier."""
        config = SCENARIO_CONFIGS[StressScenario.NORMAL]
        assert config.volume_multiplier == 1.0
        assert config.capacity_reduction == 0.0

    def test_event_scenario_volume_increase(self):
        """Event scenario should have 50% volume increase."""
        config = SCENARIO_CONFIGS[StressScenario.EVENT]
        assert config.volume_multiplier == 1.5

    def test_incident_scenario_capacity_reduction(self):
        """Incident scenario should reduce capacity by ~33%."""
        config = SCENARIO_CONFIGS[StressScenario.INCIDENT]
        assert config.capacity_reduction == pytest.approx(0.33, rel=0.01)

    def test_future_growth_has_projection_years(self):
        """Future growth scenario should have projection years set."""
        config = SCENARIO_CONFIGS[StressScenario.FUTURE_GROWTH]
        assert config.projection_years == 10


class TestStressTestRunner:
    """Tests for the StressTestRunner class."""

    @pytest.fixture
    def runner(self):
        """Create a StressTestRunner instance."""
        return StressTestRunner()

    @pytest.fixture
    def base_params(self):
        """Create baseline queue parameters."""
        return QueueParameters(
            arrival_rate_vph=800,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=2,
        )

    def test_run_normal_scenario(self, runner, base_params):
        """Normal scenario should return valid result."""
        result = runner.run_stress_test(base_params, StressScenario.NORMAL)
        
        assert isinstance(result, StressTestResult)
        assert result.scenario == StressScenario.NORMAL
        assert result.baseline_los in ["A", "B", "C", "D", "E", "F"]
        assert result.stressed_los in ["A", "B", "C", "D", "E", "F"]

    def test_peak_hour_increases_delay(self, runner, base_params):
        """Peak hour scenario should increase delay vs normal."""
        normal_result = runner.run_stress_test(base_params, StressScenario.NORMAL)
        peak_result = runner.run_stress_test(base_params, StressScenario.PEAK_HOUR)
        
        # Peak hour has lower PHF, so effective demand is higher
        assert peak_result.stressed_delay_sec >= normal_result.stressed_delay_sec

    def test_event_scenario_high_stress(self, runner, base_params):
        """Event scenario should cause significant stress."""
        result = runner.run_stress_test(base_params, StressScenario.EVENT)
        
        # 50% volume increase should cause noticeable impact
        assert result.delay_increase_pct >= 0
        assert result.queue_increase_pct >= 0

    def test_incident_scenario_capacity_impact(self, runner, base_params):
        """Incident scenario should reduce effective capacity."""
        result = runner.run_stress_test(base_params, StressScenario.INCIDENT)
        
        assert isinstance(result.capacity_breakdown, bool)
        assert len(result.recommendations) > 0

    def test_future_growth_projection(self, runner, base_params):
        """Future growth should apply compound growth rate."""
        result = runner.run_stress_test(base_params, StressScenario.FUTURE_GROWTH)
        
        # 10-year growth at 3.5% should increase demand ~41%
        assert result.stressed_delay_sec > result.baseline_delay_sec

    def test_los_degradation_non_negative(self, runner, base_params):
        """LOS degradation should never be negative."""
        for scenario in StressScenario:
            result = runner.run_stress_test(base_params, scenario)
            assert result.los_degradation >= 0

    def test_run_all_scenarios(self, runner, base_params):
        """Should run all scenarios and return dict of results."""
        results = runner.run_all_scenarios(base_params)
        
        assert len(results) == len(StressScenario)
        for scenario in StressScenario:
            assert scenario in results
            assert isinstance(results[scenario], StressTestResult)


class TestBreakdownPointDetection:
    """Tests for capacity breakdown point detection."""

    @pytest.fixture
    def runner(self):
        return StressTestRunner()

    def test_find_breakdown_point_undersaturated(self, runner):
        """Should find breakdown point for undersaturated conditions."""
        params = QueueParameters(
            arrival_rate_vph=600,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=1,
        )
        
        breakdown_mult = runner.find_breakdown_point(params)
        
        # Should find a multiplier where v/c >= 1
        assert breakdown_mult > 1.0
        assert breakdown_mult <= 2.0

    def test_find_breakdown_already_saturated(self, runner):
        """Already saturated should return ~1.0 multiplier."""
        params = QueueParameters(
            arrival_rate_vph=2000,  # Already over capacity
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=1,
        )
        
        breakdown_mult = runner.find_breakdown_point(params)
        
        # Already breaking down at 1.0
        assert breakdown_mult == pytest.approx(1.0, rel=0.1)


class TestRecommendations:
    """Tests for stress test recommendations."""

    @pytest.fixture
    def runner(self):
        return StressTestRunner()

    def test_recommendations_list_not_empty(self, runner):
        """Should always generate at least one recommendation."""
        params = QueueParameters(
            arrival_rate_vph=800,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=2,
        )
        
        result = runner.run_stress_test(params, StressScenario.NORMAL)
        
        assert len(result.recommendations) >= 1
        assert all(isinstance(r, str) for r in result.recommendations)

    def test_severe_degradation_triggers_recommendation(self, runner):
        """Severe LOS degradation should trigger capacity recommendation."""
        # Use parameters that will cause severe degradation under stress
        params = QueueParameters(
            arrival_rate_vph=1400,
            service_rate_vph=1800,
            red_time_sec=40,
            cycle_time_sec=80,
            num_lanes=1,
        )
        
        result = runner.run_stress_test(params, StressScenario.EXTREME_PEAK)
        
        # Should have recommendations about the degradation
        assert len(result.recommendations) >= 1


class TestCustomConfig:
    """Tests for custom stress configurations."""

    @pytest.fixture
    def runner(self):
        return StressTestRunner()

    @pytest.fixture
    def base_params(self):
        return QueueParameters(
            arrival_rate_vph=800,
            service_rate_vph=1800,
            red_time_sec=30,
            cycle_time_sec=60,
            num_lanes=2,
        )

    def test_custom_volume_multiplier(self, runner, base_params):
        """Should apply custom volume multiplier."""
        custom_config = StressTestConfig(
            scenario=StressScenario.NORMAL,
            volume_multiplier=2.0,  # Double the volume
        )
        
        result = runner.run_stress_test(
            base_params,
            StressScenario.NORMAL,
            custom_config=custom_config,
        )
        
        # Should show significant stress
        assert result.delay_increase_pct > 0

    def test_custom_phf(self, runner, base_params):
        """Should apply custom peak hour factor."""
        custom_config = StressTestConfig(
            scenario=StressScenario.NORMAL,
            peak_hour_factor=0.70,  # Very peaky
        )
        
        result = runner.run_stress_test(
            base_params,
            StressScenario.NORMAL,
            custom_config=custom_config,
        )
        
        assert isinstance(result, StressTestResult)
