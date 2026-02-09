"""
Tests for Junction AI

Sprint 6 Task S6-T5 verification.
"""

import pytest

from app.application.services.junction_ai import (
    JunctionAI,
    CustomDesignRequest,
    AIDesignSuggestion,
)


class TestCustomDesignRequest:
    """Tests for CustomDesignRequest."""

    def test_create_request(self):
        """Should create design request."""
        request = CustomDesignRequest(
            volume_vph=2500,
            approaches=4,
            speed_kph=50,
            pedestrian_volume_pph=200,
            max_width_m=50,
            max_length_m=60,
            budget_class="moderate",
        )
        assert request.volume_vph == 2500
        assert request.must_be_signalized is False


class TestAIDesignSuggestion:
    """Tests for AIDesignSuggestion."""

    def test_create_suggestion(self):
        """Should create suggestion."""
        suggestion = AIDesignSuggestion(
            suggested_design="4-Phase Signal",
            modifications=["Add pedestrian phase"],
            hybrid_elements=["NACTO crossing"],
            rationale="High volume requires signal",
            confidence=0.8,
            irc_considerations=["IRC:92 compliant"],
            implementation_notes=["Conduct study"],
            estimated_cost_class="medium",
        )
        assert suggestion.confidence == 0.8


class TestJunctionAI:
    """Tests for JunctionAI."""

    def test_init_without_api_key(self):
        """Should initialize without API key."""
        ai = JunctionAI()
        assert ai.use_ai is False

    def test_init_with_api_key(self):
        """Should detect API key."""
        ai = JunctionAI(api_key="test-key")
        assert ai.use_ai is True

    @pytest.mark.asyncio
    async def test_suggest_design_low_volume(self):
        """Should suggest priority junction for low volume."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=500,
            approaches=4,
            speed_kph=40,
            pedestrian_volume_pph=50,
            max_width_m=30,
            max_length_m=30,
            budget_class="limited",
        )
        
        suggestion = await ai.suggest_design(request)
        
        assert "Priority" in suggestion.suggested_design or "junction" in suggestion.suggested_design.lower()
        assert suggestion.estimated_cost_class == "low"

    @pytest.mark.asyncio
    async def test_suggest_design_medium_volume(self):
        """Should suggest roundabout or signal for medium volume."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=1500,
            approaches=4,
            speed_kph=50,
            pedestrian_volume_pph=100,
            max_width_m=50,
            max_length_m=50,
            budget_class="moderate",
        )
        
        suggestion = await ai.suggest_design(request)
        
        assert suggestion.suggested_design is not None
        assert suggestion.estimated_cost_class in ["low", "medium"]

    @pytest.mark.asyncio
    async def test_suggest_design_high_volume(self):
        """Should suggest signal for high volume."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=3500,
            approaches=4,
            speed_kph=50,
            pedestrian_volume_pph=200,
            max_width_m=60,
            max_length_m=60,
            budget_class="flexible",
        )
        
        suggestion = await ai.suggest_design(request)
        
        assert "Signal" in suggestion.suggested_design
        assert suggestion.estimated_cost_class == "medium"

    @pytest.mark.asyncio
    async def test_suggest_design_very_high_volume(self):
        """Should suggest grade separation for very high volume."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=8000,
            approaches=4,
            speed_kph=80,
            pedestrian_volume_pph=50,
            max_width_m=200,
            max_length_m=200,
            budget_class="flexible",
        )
        
        suggestion = await ai.suggest_design(request)
        
        assert suggestion.estimated_cost_class in ["high", "very_high"]

    @pytest.mark.asyncio
    async def test_pedestrian_modifications(self):
        """Should suggest pedestrian mods for high ped volume."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=2000,
            approaches=4,
            speed_kph=40,
            pedestrian_volume_pph=500,  # High pedestrian
            max_width_m=50,
            max_length_m=50,
            budget_class="moderate",
        )
        
        suggestion = await ai.suggest_design(request)
        
        # Should have pedestrian-related modification
        ped_related = any(
            "pedestrian" in mod.lower() or "ped" in mod.lower()
            for mod in suggestion.modifications
        )
        assert ped_related

    @pytest.mark.asyncio
    async def test_cycle_facilities(self):
        """Should include cycle facilities when required."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=2000,
            approaches=4,
            speed_kph=40,
            pedestrian_volume_pph=100,
            max_width_m=60,
            max_length_m=60,
            budget_class="moderate",
            cycle_facilities_required=True,
        )
        
        suggestion = await ai.suggest_design(request)
        
        # Should have cycle-related modification or hybrid element
        cycle_related = (
            any("cycle" in mod.lower() for mod in suggestion.modifications) or
            any("cycle" in el.lower() or "NACTO" in el for el in suggestion.hybrid_elements)
        )
        assert cycle_related

    @pytest.mark.asyncio
    async def test_space_constraints(self):
        """Should note space constraints."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=2000,
            approaches=4,
            speed_kph=40,
            pedestrian_volume_pph=100,
            max_width_m=30,  # Constrained
            max_length_m=30,  # Constrained
            budget_class="moderate",
        )
        
        suggestion = await ai.suggest_design(request)
        
        # Should have space-related modification
        space_related = any(
            "compact" in mod.lower() or "space" in mod.lower() or "width" in mod.lower()
            for mod in suggestion.modifications
        )
        assert space_related

    def test_irc_compliance_validation(self):
        """Should validate IRC compliance."""
        ai = JunctionAI()
        
        # Valid signal params
        result = ai.validate_irc_compliance(
            {"cycle_time_sec": 90, "min_green_sec": 15},
            "IRC:92",
        )
        assert result["compliant"] is True

    def test_irc_compliance_violation(self):
        """Should detect IRC violations."""
        ai = JunctionAI()
        
        # Invalid green time
        result = ai.validate_irc_compliance(
            {"cycle_time_sec": 90, "min_green_sec": 3},
            "IRC:92",
        )
        assert result["compliant"] is False

    def test_build_prompt(self):
        """Should build valid prompt."""
        ai = JunctionAI()
        
        request = CustomDesignRequest(
            volume_vph=2000,
            approaches=4,
            speed_kph=50,
            pedestrian_volume_pph=100,
            max_width_m=50,
            max_length_m=50,
            budget_class="moderate",
            near_match_designs=["roundabout-1"],
        )
        
        prompt = ai._build_prompt(request)
        
        assert "2000" in prompt
        assert "IRC" in prompt
        assert "roundabout-1" in prompt

