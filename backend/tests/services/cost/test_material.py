"""
AXIOM Urban V3.0 - Material Calculator Tests
"""

import pytest
from pathlib import Path

from app.application.services.cost.material import MaterialCalculator, MaterialEstimate, MaterialItem


class TestMaterialCalculator:
    """Tests for the MaterialCalculator class."""
    
    @pytest.fixture
    def calculator(self):
        """Create a material calculator instance."""
        return MaterialCalculator()
    
    def test_create_calculator(self, calculator):
        """Test calculator creation."""
        assert calculator is not None
        assert calculator.rates_data is not None
        assert "items" in calculator.rates_data
    
    def test_get_rate(self, calculator):
        """Test getting a rate by code."""
        rate = calculator.get_rate("PV-001")
        
        assert rate is not None
        assert rate["code"] == "PV-001"
        assert "base_rate_inr" in rate
        assert rate["base_rate_inr"] > 0
    
    def test_get_rate_not_found(self, calculator):
        """Test getting non-existent rate."""
        rate = calculator.get_rate("INVALID-999")
        
        assert rate is None
    
    def test_get_rates_by_category(self, calculator):
        """Test getting rates by category."""
        pavement_rates = calculator.get_rates_by_category("pavement")
        
        assert len(pavement_rates) > 0
        assert all(r["category"] == "pavement" for r in pavement_rates)
    
    def test_get_state_info(self, calculator):
        """Test getting state info."""
        mh_info = calculator.get_state_info("MH")
        
        assert mh_info["name"] == "Maharashtra"
        assert "multiplier" in mh_info
        assert mh_info["multiplier"] == 1.0  # Base state
    
    def test_get_state_info_with_multiplier(self, calculator):
        """Test state with different multiplier."""
        hp_info = calculator.get_state_info("HP")
        
        assert hp_info["name"] == "Himachal Pradesh"
        assert hp_info["multiplier"] > 1.0  # Hill state premium
    
    def test_calculate_item_cost(self, calculator):
        """Test calculating cost for a single item."""
        item = calculator.calculate_item_cost(
            code="PV-001",
            quantity=100,
            state_code="MH",
            adjust_inflation=False,
        )
        
        assert item is not None
        assert isinstance(item, MaterialItem)
        assert item.quantity == 100
        assert item.total_cost > 0
        assert item.category == "pavement"
    
    def test_calculate_item_cost_different_state(self, calculator):
        """Test cost varies by state."""
        item_mh = calculator.calculate_item_cost("PV-001", 100, "MH", adjust_inflation=False)
        item_dl = calculator.calculate_item_cost("PV-001", 100, "DL", adjust_inflation=False)
        
        # Delhi should be more expensive than Maharashtra (base)
        assert item_dl.total_cost > item_mh.total_cost
    
    def test_estimate_pavement_flexible(self, calculator):
        """Test flexible pavement estimation."""
        estimate = calculator.estimate_pavement(
            area_sqm=1000,
            pavement_type="flexible",
            state_code="MH",
            adjust_inflation=False,
        )
        
        assert isinstance(estimate, MaterialEstimate)
        assert len(estimate.items) > 0
        assert estimate.adjusted_total > 0
    
    def test_estimate_pavement_rigid(self, calculator):
        """Test rigid pavement estimation."""
        estimate = calculator.estimate_pavement(
            area_sqm=1000,
            pavement_type="rigid",
            state_code="MH",
            adjust_inflation=False,
        )
        
        assert isinstance(estimate, MaterialEstimate)
        assert estimate.adjusted_total > 0
        # Rigid pavement typically more expensive
    
    def test_estimate_signalization(self, calculator):
        """Test signalization estimation."""
        estimate = calculator.estimate_signalization(
            num_approaches=4,
            controller_phases=4,
            state_code="MH",
            include_countdown=True,
            include_loops=False,
            adjust_inflation=False,
        )
        
        assert len(estimate.items) > 0
        assert estimate.adjusted_total > 100000  # Signals are expensive
    
    def test_estimate_markings(self, calculator):
        """Test road marking estimation."""
        estimate = calculator.estimate_markings(
            lane_km=0.5,
            num_zebras=4,
            num_arrows=8,
            state_code="MH",
            use_thermoplastic=True,
            adjust_inflation=False,
        )
        
        assert len(estimate.items) > 0
        assert estimate.adjusted_total > 0
    
    def test_estimate_junction_structures(self, calculator):
        """Test junction structure estimation."""
        estimate = calculator.estimate_junction_structures(
            num_islands=2,
            median_length_m=50,
            kerb_length_m=100,
            num_bollards=8,
            state_code="MH",
            adjust_inflation=False,
        )
        
        assert len(estimate.items) >= 4
        assert estimate.adjusted_total > 0
    
    def test_get_all_categories(self, calculator):
        """Test getting all categories."""
        categories = calculator.get_all_categories()
        
        assert "pavement" in categories
        assert "signaling" in categories
        assert "markings" in categories
    
    def test_get_all_states(self, calculator):
        """Test getting all states."""
        states = calculator.get_all_states()
        
        assert len(states) >= 28  # At least 28 states
        assert any(s["code"] == "MH" for s in states)
        assert any(s["code"] == "DL" for s in states)
    
    def test_methodology_text(self, calculator):
        """Test methodology text generation."""
        text = calculator.get_methodology_text("MH")
        
        assert "Material" in text
        assert "Maharashtra" in text
        assert "PWD" in text or "DSR" in text

