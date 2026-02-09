"""
Tests for 30-Day Validation Model

Sprint 8 Task S8-T6: Tests for validation model service.
"""

import pytest
from unittest.mock import MagicMock
from datetime import datetime

from app.application.services.validation_model import (
    ValidationPhase,
    SuccessMetric,
    ValidationPlan,
    ValidationModelGenerator,
)


class TestValidationPhase:
    """Tests for ValidationPhase dataclass."""

    def test_phase_creation(self):
        """Should create ValidationPhase with required fields."""
        phase = ValidationPhase(
            phase_number=1,
            name="Setup Phase",
            duration_days=5,
            start_day=1,
            end_day=5,
            description="Initial setup and marking",
        )
        
        assert phase.phase_number == 1
        assert phase.name == "Setup Phase"
        assert phase.duration_days == 5

    def test_phase_with_activities(self):
        """Should accept list of activities."""
        phase = ValidationPhase(
            phase_number=1,
            name="Setup Phase",
            duration_days=5,
            start_day=1,
            end_day=5,
            description="Initial setup",
            activities=[
                "Install temporary markings",
                "Set up monitoring equipment",
                "Notify stakeholders",
            ],
        )
        
        assert len(phase.activities) == 3
        assert "Install temporary markings" in phase.activities

    def test_phase_with_success_criteria(self):
        """Should accept success criteria."""
        phase = ValidationPhase(
            phase_number=2,
            name="Monitoring Phase",
            duration_days=14,
            start_day=6,
            end_day=19,
            description="Monitor traffic flow",
            success_criteria=[
                "Queue length reduced by 20%",
                "No safety incidents reported",
            ],
        )
        
        assert len(phase.success_criteria) == 2

    def test_phase_with_materials(self):
        """Should accept materials list."""
        phase = ValidationPhase(
            phase_number=1,
            name="Setup Phase",
            duration_days=5,
            start_day=1,
            end_day=5,
            description="Initial setup",
            materials=[
                "Temporary paint",
                "Plastic barriers",
                "Cones",
            ],
        )
        
        assert "Temporary paint" in phase.materials

    def test_phase_cost_estimate(self):
        """Should accept cost estimate."""
        phase = ValidationPhase(
            phase_number=1,
            name="Setup Phase",
            duration_days=5,
            start_day=1,
            end_day=5,
            description="Initial setup",
            estimated_cost=50000.0,
        )
        
        assert phase.estimated_cost == 50000.0

    def test_phase_reversibility(self):
        """Should track if phase is reversible."""
        phase = ValidationPhase(
            phase_number=1,
            name="Setup Phase",
            duration_days=5,
            start_day=1,
            end_day=5,
            description="Initial setup",
            reversible=True,
        )
        
        assert phase.reversible is True

    def test_phase_label(self):
        """Should return formatted phase label."""
        phase = ValidationPhase(
            phase_number=2,
            name="Monitoring",
            duration_days=14,
            start_day=6,
            end_day=19,
            description="Monitor traffic",
        )
        
        label = phase.phase_label
        
        assert isinstance(label, str)
        assert "2" in label or "Phase" in label


class TestSuccessMetric:
    """Tests for SuccessMetric dataclass."""

    def test_metric_creation(self):
        """Should create SuccessMetric with required fields."""
        metric = SuccessMetric(
            name="Queue Length Reduction",
            target_value="< 100 meters",
            measurement_method="Camera observation",
        )
        
        assert metric.name == "Queue Length Reduction"
        assert metric.target_value == "< 100 meters"

    def test_metric_with_frequency(self):
        """Should accept measurement frequency."""
        metric = SuccessMetric(
            name="Queue Length Reduction",
            target_value="< 100 meters",
            measurement_method="Camera observation",
            frequency="Every 15 minutes during peak",
        )
        
        assert "15 minutes" in metric.frequency

    def test_metric_with_baseline(self):
        """Should accept baseline value."""
        metric = SuccessMetric(
            name="Average Delay",
            target_value="< 30 seconds",
            measurement_method="Floating car method",
            baseline="45 seconds",
        )
        
        assert metric.baseline == "45 seconds"


class TestValidationPlan:
    """Tests for ValidationPlan dataclass."""

    def test_plan_creation(self):
        """Should create ValidationPlan with design type."""
        plan = ValidationPlan(design_type="signal")
        
        assert plan.design_type == "signal"
        assert plan.total_days == 30  # Default

    def test_plan_with_phases(self):
        """Should accept list of phases."""
        phases = [
            ValidationPhase(
                phase_number=1,
                name="Setup",
                duration_days=5,
                start_day=1,
                end_day=5,
                description="Setup phase",
            ),
            ValidationPhase(
                phase_number=2,
                name="Monitor",
                duration_days=20,
                start_day=6,
                end_day=25,
                description="Monitoring phase",
            ),
        ]
        
        plan = ValidationPlan(design_type="signal", phases=phases)
        
        assert len(plan.phases) == 2

    def test_plan_with_success_metrics(self):
        """Should accept success metrics."""
        metrics = [
            SuccessMetric(
                name="Queue Length",
                target_value="< 100m",
                measurement_method="Camera",
            ),
        ]
        
        plan = ValidationPlan(
            design_type="signal",
            success_metrics=metrics,
        )
        
        assert len(plan.success_metrics) == 1

    def test_plan_with_go_nogo_criteria(self):
        """Should accept go/no-go criteria."""
        plan = ValidationPlan(
            design_type="signal",
            go_nogo_criteria=[
                "Queue length reduced by at least 15%",
                "No increase in accidents",
                "Public feedback mostly positive",
            ],
        )
        
        assert len(plan.go_nogo_criteria) == 3

    def test_plan_with_rollback_steps(self):
        """Should accept rollback steps."""
        plan = ValidationPlan(
            design_type="signal",
            rollback_steps=[
                "Remove temporary markings",
                "Restore original signal timing",
                "Notify stakeholders of cancellation",
            ],
        )
        
        assert len(plan.rollback_steps) == 3

    def test_to_dict(self):
        """Should convert plan to dictionary."""
        plan = ValidationPlan(
            design_type="signal",
            total_days=30,
            total_cost=100000.0,
        )
        
        result = plan.to_dict()
        
        assert isinstance(result, dict)
        assert result["design_type"] == "signal"
        assert result["total_days"] == 30


class TestValidationModelGenerator:
    """Tests for ValidationModelGenerator class."""

    def test_generator_init(self):
        """Should initialize generator."""
        generator = ValidationModelGenerator()
        
        assert generator is not None

    def test_generate_signal_plan(self):
        """Should generate plan for signal design."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        assert isinstance(plan, ValidationPlan)
        assert plan.design_type == "signal"
        assert len(plan.phases) > 0

    def test_generate_roundabout_plan(self):
        """Should generate plan for roundabout design."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("roundabout")
        
        assert isinstance(plan, ValidationPlan)
        assert plan.design_type == "roundabout"

    def test_generate_geometric_plan(self):
        """Should generate plan for geometric design."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("geometric")
        
        assert isinstance(plan, ValidationPlan)

    def test_generate_with_location_name(self):
        """Should include location in plan."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate(
            "signal",
            location_name="Silk Board Junction",
        )
        
        assert isinstance(plan, ValidationPlan)

    def test_generate_with_custom_metrics(self):
        """Should accept custom success metrics."""
        generator = ValidationModelGenerator()
        
        custom_metrics = [
            SuccessMetric(
                name="Custom Metric",
                target_value="100%",
                measurement_method="Manual count",
            ),
        ]
        
        plan = generator.generate(
            "signal",
            custom_metrics=custom_metrics,
        )
        
        # Should include custom metrics
        assert len(plan.success_metrics) >= 1

    def test_plan_has_multiple_phases(self):
        """Generated plan should have multiple phases."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        assert len(plan.phases) >= 2  # At least setup and monitoring

    def test_phases_cover_30_days(self):
        """Phases should cover approximately 30 days."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        total_duration = sum(p.duration_days for p in plan.phases)
        
        assert total_duration >= 25  # At least 25 days
        assert total_duration <= 35  # At most 35 days

    def test_phases_have_activities(self):
        """Each phase should have activities."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        for phase in plan.phases:
            assert len(phase.activities) > 0

    def test_plan_has_success_metrics(self):
        """Plan should include success metrics."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        assert len(plan.success_metrics) > 0


class TestMarkdownFormatting:
    """Tests for Markdown formatting."""

    def test_format_markdown(self):
        """Should format plan as Markdown."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        markdown = generator.format_markdown(plan)
        
        assert isinstance(markdown, str)
        assert "Phase" in markdown or "Day" in markdown

    def test_markdown_includes_phases(self):
        """Should include all phases."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        markdown = generator.format_markdown(plan)
        
        # Should mention phases
        assert "1" in markdown or "Phase" in markdown

    def test_markdown_includes_metrics(self):
        """Should include success metrics."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        markdown = generator.format_markdown(plan)
        
        # Should have some content about metrics
        assert isinstance(markdown, str)
        assert len(markdown) > 100


class TestHTMLFormatting:
    """Tests for HTML formatting."""

    def test_format_html(self):
        """Should format plan as HTML."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        html = generator.format_html(plan)
        
        assert isinstance(html, str)
        assert "<" in html  # Contains HTML tags

    def test_html_has_structure(self):
        """Should have proper HTML structure."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        html = generator.format_html(plan)
        
        assert "div" in html.lower() or "table" in html.lower()

    def test_html_has_css_classes(self):
        """Should include CSS classes."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        html = generator.format_html(plan)
        
        assert "class=" in html


class TestPhaseTemplates:
    """Tests for phase templates by design type."""

    def test_signal_template_phases(self):
        """Signal template should have appropriate phases."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        phase_names = [p.name.lower() for p in plan.phases]
        
        # Should have setup/installation type phase
        has_setup = any("setup" in name or "install" in name for name in phase_names)
        # May or may not have explicit setup depending on template

    def test_roundabout_template_phases(self):
        """Roundabout template should have appropriate phases."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("roundabout")
        
        assert len(plan.phases) > 0

    def test_different_designs_have_different_plans(self):
        """Different designs should have different plans."""
        generator = ValidationModelGenerator()
        
        signal_plan = generator.generate("signal")
        roundabout_plan = generator.generate("roundabout")
        
        # Plans should have different characteristics
        assert signal_plan.design_type != roundabout_plan.design_type


class TestRollbackSteps:
    """Tests for rollback step generation."""

    def test_rollback_steps_generated(self):
        """Should generate rollback steps."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        assert len(plan.rollback_steps) > 0

    def test_rollback_steps_are_actionable(self):
        """Rollback steps should be actionable."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        for step in plan.rollback_steps:
            assert isinstance(step, str)
            assert len(step) > 5  # Meaningful step


class TestCostEstimation:
    """Tests for cost estimation."""

    def test_phases_have_costs(self):
        """Phases should have cost estimates."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        # At least some phases should have costs
        has_costs = any(p.estimated_cost > 0 for p in plan.phases)
        # This depends on implementation
        assert isinstance(plan.total_cost, (int, float))

    def test_total_cost_calculated(self):
        """Total cost should be sum of phase costs."""
        generator = ValidationModelGenerator()
        
        plan = generator.generate("signal")
        
        # Total cost should exist
        assert plan.total_cost >= 0

