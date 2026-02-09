"""
AXIOM Urban V3.0 - Methodology Generator Tests
"""

import pytest

from app.application.services.cost.estimator import CostEstimator, CostEstimate
from app.application.services.cost.methodology import MethodologyGenerator


class TestMethodologyGenerator:
    """Tests for the MethodologyGenerator class."""
    
    @pytest.fixture
    def generator(self):
        """Create a methodology generator instance."""
        return MethodologyGenerator()
    
    @pytest.fixture
    def sample_estimate(self):
        """Create a sample estimate for testing."""
        estimator = CostEstimator()
        return estimator.estimate_junction_redesign(
            design_type="Signal",
            area_sqm=1000,
            num_approaches=4,
            state_code="MH",
            city_name="Mumbai",
        )
    
    def test_create_generator(self, generator):
        """Test generator creation."""
        assert generator is not None
    
    def test_generate_full_methodology(self, generator, sample_estimate):
        """Test full methodology document generation."""
        text = generator.generate(sample_estimate)
        
        assert "# Cost Estimation Methodology" in text
        assert "## Overview" in text
        assert "## Data Sources" in text
        assert "## Material Cost" in text
        assert "## Labor Cost" in text
        assert "## Disclaimer" in text
    
    def test_generate_summary(self, generator, sample_estimate):
        """Test summary generation."""
        summary = generator.generate_summary(sample_estimate)
        
        assert len(summary) < 500  # Should be concise
        assert "PWD" in summary or "DSR" in summary
        assert "inflation" in summary.lower()
    
    def test_generate_for_report(self, generator, sample_estimate):
        """Test report-formatted output."""
        result = generator.generate_for_report(sample_estimate)
        
        assert "title" in result
        assert "summary" in result
        assert "dsr_source" in result
        assert "full_text" in result
        assert result["state_name"] == "Maharashtra"
    
    def test_format_cost_table(self, generator, sample_estimate):
        """Test cost table formatting."""
        table = generator.format_cost_table(sample_estimate)
        
        assert "| Category" in table
        assert "Material" in table
        assert "Grand Total" in table
        assert "|" in table  # Markdown table format
    
    def test_tier_names(self, generator):
        """Test tier name mapping."""
        assert "Tier 1" in generator._tier_name(1)
        assert "Metro" in generator._tier_name(1)
        assert "Tier 3" in generator._tier_name(3)
        assert "Town" in generator._tier_name(3)
    
    def test_methodology_sections_ordered(self, generator, sample_estimate):
        """Test that sections are in correct order."""
        text = generator.generate(sample_estimate)
        
        # Check order of sections
        overview_pos = text.find("## Overview")
        sources_pos = text.find("## Data Sources")
        material_pos = text.find("## Material Cost")
        labor_pos = text.find("## Labor Cost")
        disclaimer_pos = text.find("## Disclaimer")
        
        assert overview_pos < sources_pos < material_pos < labor_pos < disclaimer_pos


class TestMethodologyIntegration:
    """Integration tests for methodology with estimator."""
    
    def test_estimator_methodology(self):
        """Test methodology through estimator."""
        estimator = CostEstimator()
        text = estimator.get_methodology_text("KA", 1)
        
        assert "Karnataka" in text or "Material" in text
        assert "Labor" in text
        assert "Inflation" in text

