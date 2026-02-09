"""
AXIOM Urban V3.0 - Labor Calculator Tests
"""

import pytest

from app.application.services.cost.labor import LaborCalculator, LaborEstimate, LaborItem


class TestLaborCalculator:
    """Tests for the LaborCalculator class."""
    
    @pytest.fixture
    def calculator(self):
        """Create a labor calculator instance."""
        return LaborCalculator()
    
    def test_create_calculator(self, calculator):
        """Test calculator creation."""
        assert calculator is not None
    
    def test_get_base_rates(self, calculator):
        """Test getting base labor rates."""
        rates = calculator.get_base_rates("MH")
        
        assert "skilled" in rates
        assert "semi_skilled" in rates
        assert "unskilled" in rates
        assert rates["skilled"] > rates["semi_skilled"] > rates["unskilled"]
    
    def test_get_tier_info(self, calculator):
        """Test getting city tier info."""
        tier1 = calculator.get_tier_info(1)
        tier3 = calculator.get_tier_info(3)
        
        assert tier1["multiplier"] > tier3["multiplier"]
        assert "Metro" in tier1["name"]
    
    def test_get_tier_for_city(self, calculator):
        """Test determining tier from city name."""
        assert calculator.get_tier_for_city("Mumbai") == 1
        assert calculator.get_tier_for_city("Lucknow") == 2
        assert calculator.get_tier_for_city("Generic Town") == 3
    
    def test_calculate_labor(self, calculator):
        """Test calculating labor for a work type."""
        item = calculator.calculate_labor(
            work_type="pavement_bituminous",
            quantity=1000,
            state_code="MH",
            city_tier=2,
            adjust_inflation=False,
        )
        
        assert isinstance(item, LaborItem)
        assert item.labor_cost > 0
        assert item.skilled_days >= 0
    
    def test_calculate_labor_tier_difference(self, calculator):
        """Test that tier affects labor cost."""
        item_t1 = calculator.calculate_labor("pavement_bituminous", 1000, "MH", 1, False)
        item_t3 = calculator.calculate_labor("pavement_bituminous", 1000, "MH", 3, False)
        
        assert item_t1.labor_cost > item_t3.labor_cost  # Tier 1 more expensive
    
    def test_calculate_labor_unknown_type(self, calculator):
        """Test handling of unknown work type."""
        item = calculator.calculate_labor("unknown_work_type", 100, "MH", 2, False)
        
        assert item is None
    
    def test_estimate_pavement_labor(self, calculator):
        """Test pavement labor estimation."""
        estimate = calculator.estimate_pavement_labor(
            area_sqm=1000,
            pavement_type="flexible",
            state_code="MH",
            city_tier=2,
            adjust_inflation=False,
        )
        
        assert isinstance(estimate, LaborEstimate)
        assert len(estimate.items) > 0
        assert estimate.total_cost > 0
    
    def test_estimate_signal_labor(self, calculator):
        """Test signal installation labor."""
        estimate = calculator.estimate_signal_labor(
            num_signals=8,
            num_controllers=1,
            cable_length_m=200,
            state_code="MH",
            city_tier=2,
            adjust_inflation=False,
        )
        
        assert len(estimate.items) == 3  # Signals, controller, cable
        assert estimate.total_cost > 0
    
    def test_estimate_marking_labor(self, calculator):
        """Test road marking labor."""
        estimate = calculator.estimate_marking_labor(
            marking_sqm=500,
            use_thermoplastic=True,
            state_code="MH",
            city_tier=2,
            adjust_inflation=False,
        )
        
        assert len(estimate.items) == 1
        assert estimate.total_cost > 0
    
    def test_estimate_structure_labor(self, calculator):
        """Test structure labor estimation."""
        estimate = calculator.estimate_structure_labor(
            kerb_length_m=100,
            median_length_m=50,
            num_islands=1,
            num_lights=4,
            num_signs=8,
            state_code="MH",
            city_tier=2,
            adjust_inflation=False,
        )
        
        assert len(estimate.items) >= 5
        assert estimate.total_cost > 0
    
    def test_methodology_text(self, calculator):
        """Test methodology text generation."""
        text = calculator.get_methodology_text("MH", 2)
        
        assert "Labor" in text
        assert "Skilled" in text or "skilled" in text
        assert "Tier" in text

