"""
Tests for Growth Projector Service

Sprint 3 Task S3-T4: Verify vehicle growth projections.
"""

import pytest
from datetime import datetime

from app.application.services.growth_projector import (
    GrowthProjector,
    GrowthParameters,
    GrowthScenario,
)


class TestCompoundGrowth:
    """Tests for compound growth projection."""

    def test_basic_projection(self):
        """Should project volume correctly."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.05,  # 5%
        )
        
        result = projector.project_volume(params, target_year=2029)
        
        # 5 years at 5% = 1.05^5 = 1.276
        expected = 1000 * (1.05 ** 5)
        assert result.projected_volume_vph == pytest.approx(expected, rel=0.01)

    def test_zero_growth(self):
        """Zero growth should maintain volume."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=2000,
            base_year=2024,
            annual_growth_rate=0.0,
        )
        
        result = projector.project_volume(params, target_year=2034)
        
        assert result.projected_volume_vph == pytest.approx(2000, rel=0.01)

    def test_growth_factor_calculated(self):
        """Should calculate correct growth factor."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2020,
            annual_growth_rate=0.04,
        )
        
        result = projector.project_volume(params, target_year=2025)
        
        expected_factor = 1.04 ** 5
        assert result.growth_factor == pytest.approx(expected_factor, rel=0.01)


class TestGrowthScenarios:
    """Tests for different growth scenarios."""

    def test_low_scenario(self):
        """Low scenario should project less than medium."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.05,
        )
        
        low_result = projector.project_volume(params, 2034, GrowthScenario.LOW)
        medium_result = projector.project_volume(params, 2034, GrowthScenario.MEDIUM)
        
        assert low_result.projected_volume_vph < medium_result.projected_volume_vph

    def test_high_scenario(self):
        """High scenario should project more than medium."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.04,
        )
        
        medium_result = projector.project_volume(params, 2034, GrowthScenario.MEDIUM)
        high_result = projector.project_volume(params, 2034, GrowthScenario.HIGH)
        
        assert high_result.projected_volume_vph > medium_result.projected_volume_vph


class TestSaturationModel:
    """Tests for logistic saturation model."""

    def test_saturation_cap(self):
        """Should cap at saturation volume."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=4000,
            base_year=2024,
            annual_growth_rate=0.10,  # High growth
            saturation_volume_vph=5000,
        )
        
        # Very far future
        result = projector.project_volume(params, 2050, GrowthScenario.SATURATION)
        
        assert result.projected_volume_vph <= 5000
        assert result.is_saturated is True

    def test_years_to_saturation(self):
        """Should calculate years to saturation."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.05,
            saturation_volume_vph=2000,
        )
        
        result = projector.project_volume(params, 2030)
        
        # Should estimate years to reach saturation
        assert result.years_to_saturation is not None
        assert result.years_to_saturation > 0


class TestTimeSeriesProjection:
    """Tests for time series projections."""

    def test_time_series_length(self):
        """Should generate correct number of years."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.03,
        )
        
        result = projector.project_time_series(params, end_year=2034)
        
        assert len(result.years) == 11  # 2024-2034 inclusive
        assert len(result.volumes) == 11

    def test_time_series_monotonic(self):
        """Volumes should increase monotonically (with positive growth)."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.05,
        )
        
        result = projector.project_time_series(params, end_year=2030)
        
        for i in range(1, len(result.volumes)):
            assert result.volumes[i] >= result.volumes[i-1]


class TestConfidenceBands:
    """Tests for confidence interval calculations."""

    def test_confidence_widens_with_time(self):
        """Confidence bands should widen with projection distance."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.04,
        )
        
        result_short = projector.project_volume(params, 2026)
        result_long = projector.project_volume(params, 2040)
        
        short_range = result_short.confidence_band_high - result_short.confidence_band_low
        long_range = result_long.confidence_band_high - result_long.confidence_band_low
        
        assert long_range > short_range


class TestBackwardExtrapolation:
    """Tests for backward extrapolation."""

    def test_extrapolate_past(self):
        """Should extrapolate backward correctly."""
        projector = GrowthProjector()
        params = GrowthParameters(
            base_volume_vph=1000,
            base_year=2024,
            annual_growth_rate=0.05,
        )
        
        result = projector.project_volume(params, target_year=2019)
        
        # Going back 5 years at 5%
        expected = 1000 / (1.05 ** 5)
        assert result.projected_volume_vph == pytest.approx(expected, rel=0.01)


class TestRequiredRate:
    """Tests for required growth rate calculation."""

    def test_calculate_required_rate(self):
        """Should calculate rate to reach target."""
        rate = GrowthProjector.calculate_required_rate(
            current_volume=1000,
            target_volume=2000,
            years=10,
        )
        
        # Should be about 7.2% to double in 10 years
        assert rate == pytest.approx(0.072, rel=0.01)

    def test_zero_years_returns_zero(self):
        """Zero years should return zero rate."""
        rate = GrowthProjector.calculate_required_rate(1000, 2000, 0)
        assert rate == 0.0

