"""
AXIOM Urban V3.0 - Inflation Adjuster Tests
"""

import pytest
from datetime import datetime

from app.application.services.cost.inflation import InflationAdjuster, InflationResult


class TestInflationAdjuster:
    """Tests for the InflationAdjuster class."""
    
    @pytest.fixture
    def adjuster(self):
        """Create an inflation adjuster instance."""
        return InflationAdjuster(default_target_year=2026)
    
    def test_create_adjuster(self, adjuster):
        """Test adjuster creation."""
        assert adjuster is not None
        assert adjuster.default_target_year == 2026
    
    def test_adjust_to_current_wpi(self, adjuster):
        """Test WPI-based adjustment for materials."""
        result = adjuster.adjust_to_current(
            amount=1000.0,
            base_year=2020,
            target_year=2026,
            use_wpi=True,
        )
        
        assert isinstance(result, InflationResult)
        assert result.original_amount == 1000.0
        assert result.adjusted_amount > result.original_amount  # Inflation should increase
        assert result.base_year == 2020
        assert result.target_year == 2026
        assert "WPI" in result.index_used
    
    def test_adjust_to_current_cpi(self, adjuster):
        """Test CPI-based adjustment for labor."""
        result = adjuster.adjust_to_current(
            amount=500.0,
            base_year=2020,
            target_year=2026,
            use_wpi=False,
        )
        
        assert result.adjusted_amount > result.original_amount
        assert "CPI" in result.index_used
    
    def test_adjust_material_cost(self, adjuster):
        """Test material cost adjustment shorthand."""
        adjusted = adjuster.adjust_material_cost(1000.0, 2020, 2026)
        
        assert adjusted > 1000.0
    
    def test_adjust_labor_cost(self, adjuster):
        """Test labor cost adjustment shorthand."""
        adjusted = adjuster.adjust_labor_cost(750.0, 2020, 2026)
        
        assert adjusted > 750.0
    
    def test_get_inflation_rate(self, adjuster):
        """Test getting inflation rate for a year."""
        rate_2023 = adjuster.get_inflation_rate(2023)
        
        assert 0 < rate_2023 < 20  # Reasonable range
    
    def test_get_inflation_rate_extrapolated(self, adjuster):
        """Test extrapolation for future years."""
        rate_2030 = adjuster.get_inflation_rate(2030)
        
        assert rate_2030 == 4.0  # Long-term assumption
    
    def test_get_cumulative_inflation(self, adjuster):
        """Test cumulative inflation calculation."""
        cumulative = adjuster.get_cumulative_inflation(2020, 2025)
        
        assert cumulative > 0
        assert cumulative < 100  # Reasonable range
    
    def test_same_year_no_change(self, adjuster):
        """Test that same year returns original amount."""
        result = adjuster.adjust_to_current(1000.0, 2024, 2024, use_wpi=True)
        
        assert result.adjusted_amount == 1000.0
        assert result.cumulative_inflation == 0.0
    
    def test_methodology_text(self, adjuster):
        """Test methodology text generation."""
        text = adjuster.get_methodology_text()
        
        assert "Inflation" in text
        assert "WPI" in text
        assert "CPI" in text
        assert "RBI" in text

