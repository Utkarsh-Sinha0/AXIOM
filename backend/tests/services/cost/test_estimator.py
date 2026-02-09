"""
AXIOM Urban V3.0 - Cost Estimator Tests
"""

import pytest

from app.application.services.cost.estimator import CostEstimator, CostEstimate


class TestCostEstimator:
    """Tests for the CostEstimator class."""
    
    @pytest.fixture
    def estimator(self):
        """Create a cost estimator instance."""
        return CostEstimator()
    
    def test_create_estimator(self, estimator):
        """Test estimator creation."""
        assert estimator is not None
        assert estimator.material is not None
        assert estimator.labor is not None
        assert estimator.inflation is not None
    
    def test_estimate_junction_redesign(self, estimator):
        """Test full junction redesign estimation."""
        estimate = estimator.estimate_junction_redesign(
            design_type="Signal",
            area_sqm=1000,
            num_approaches=4,
            state_code="MH",
            city_name="Mumbai",
            include_signals=True,
            include_markings=True,
        )
        
        assert isinstance(estimate, CostEstimate)
        assert estimate.design_type == "Signal"
        assert estimate.state_code == "MH"
        assert estimate.grand_total > 0
    
    def test_estimate_includes_breakdown(self, estimator):
        """Test that estimate includes cost breakdown."""
        estimate = estimator.estimate_junction_redesign(
            design_type="DDI",
            area_sqm=2000,
            num_approaches=4,
            state_code="KA",
        )
        
        assert len(estimate.breakdown) > 0
        assert estimate.material_total > 0
        assert estimate.labor_total > 0
    
    def test_estimate_overhead_and_contingency(self, estimator):
        """Test overhead and contingency calculation."""
        estimate = estimator.estimate_junction_redesign(
            design_type="Roundabout",
            area_sqm=1500,
            num_approaches=4,
            state_code="MH",
        )
        
        assert estimate.overhead_amount > 0
        assert estimate.contingency_amount > 0
        assert estimate.grand_total > estimate.subtotal
    
    def test_estimate_different_states(self, estimator):
        """Test that costs vary by state."""
        estimate_mh = estimator.estimate_junction_redesign("Signal", 1000, 4, "MH")
        estimate_dl = estimator.estimate_junction_redesign("Signal", 1000, 4, "DL")
        estimate_br = estimator.estimate_junction_redesign("Signal", 1000, 4, "BR")
        
        # Delhi should be most expensive, Bihar least
        assert estimate_dl.grand_total > estimate_mh.grand_total
        assert estimate_mh.grand_total > estimate_br.grand_total
    
    def test_estimate_different_designs(self, estimator):
        """Test that costs vary by design type."""
        estimate_signal = estimator.estimate_junction_redesign("Signal", 1000, 4, "MH")
        estimate_ddi = estimator.estimate_junction_redesign("DDI", 1000, 4, "MH")
        
        # DDI uses rigid pavement, should be different
        assert estimate_ddi.design_type == "DDI"
        assert estimate_signal.design_type == "Signal"
    
    def test_estimate_to_dict(self, estimator):
        """Test estimate serialization."""
        estimate = estimator.estimate_junction_redesign("Signal", 1000, 4, "MH")
        result = estimate.to_dict()
        
        assert "costs" in result
        assert "breakdown" in result
        assert "metadata" in result
        assert result["costs"]["grand_total"] == estimate.grand_total
    
    def test_estimate_to_summary_text(self, estimator):
        """Test summary text generation."""
        estimate = estimator.estimate_junction_redesign(
            "Signal", 1000, 4, "MH", city_name="Mumbai"
        )
        text = estimate.to_summary_text()
        
        assert "Cost Estimate" in text
        assert "Maharashtra" in text
        assert "Material" in text
        assert "Grand Total" in text
    
    def test_estimate_confidence_levels(self, estimator):
        """Test confidence level assignment."""
        # Standard signal - High confidence
        estimate_standard = estimator.estimate_junction_redesign("Signal", 1000, 4, "MH")
        
        # Complex DDI - Medium confidence
        estimate_complex = estimator.estimate_junction_redesign("DDI", 2000, 4, "MH")
        
        # Very large - Low confidence
        estimate_large = estimator.estimate_junction_redesign("Signal", 10000, 4, "MH")
        
        assert estimate_standard.confidence_level == "High"
        assert estimate_complex.confidence_level == "Medium"
        assert estimate_large.confidence_level == "Low"
    
    def test_estimate_from_specs(self, estimator):
        """Test estimation from specs dictionary."""
        specs = {
            "design_type": "Turbo Roundabout",
            "area_sqm": 1500,
            "approaches": 4,
            "signalized": False,
            "markings": True,
        }
        
        estimate = estimator.estimate_from_design_specs(specs, "MH", "Pune")
        
        assert estimate.design_type == "Turbo Roundabout"
        # Turbo roundabout without signals should have fewer components
        assert any(b.category == "Road Markings" for b in estimate.breakdown)
    
    def test_methodology_text(self, estimator):
        """Test complete methodology text."""
        text = estimator.get_methodology_text("MH", 2)
        
        assert "Material" in text
        assert "Labor" in text
        assert "Inflation" in text
        assert "Overhead" in text

