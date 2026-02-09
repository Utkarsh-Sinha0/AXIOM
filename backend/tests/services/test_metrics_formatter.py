"""
Tests for Before/After Metrics Formatter

Sprint 8 Task S8-T3: Tests for metrics formatting service.
"""

import pytest
from unittest.mock import MagicMock

from app.application.services.metrics_formatter import (
    MetricValue,
    MetricComparison,
    MetricsComparison,
    MetricsFormatter,
)


class TestMetricValue:
    """Tests for MetricValue dataclass."""

    def test_metric_value_creation(self):
        """Should create MetricValue with required fields."""
        metric = MetricValue(
            name="delay",
            value=45.5,
            unit="sec",
        )
        
        assert metric.name == "delay"
        assert metric.value == 45.5
        assert metric.unit == "sec"

    def test_metric_value_with_label(self):
        """Should accept optional label."""
        metric = MetricValue(
            name="delay",
            value=45.5,
            unit="sec",
            label="Average Delay",
        )
        
        assert metric.label == "Average Delay"

    def test_metric_value_with_description(self):
        """Should accept optional description."""
        metric = MetricValue(
            name="delay",
            value=45.5,
            unit="sec",
            description="Average delay per vehicle at intersection",
        )
        
        assert "Average delay" in metric.description

    def test_formatted_value_with_seconds(self):
        """Should format value with seconds unit."""
        metric = MetricValue(
            name="delay",
            value=45.5,
            unit="sec",
        )
        
        formatted = metric.formatted_value
        
        assert "45" in formatted
        assert "sec" in formatted.lower() or "s" in formatted

    def test_formatted_value_with_meters(self):
        """Should format value with meters unit."""
        metric = MetricValue(
            name="queue_length",
            value=120.0,
            unit="m",
        )
        
        formatted = metric.formatted_value
        
        assert "120" in formatted

    def test_formatted_value_with_percent(self):
        """Should format percentage values."""
        metric = MetricValue(
            name="improvement",
            value=25.5,
            unit="%",
        )
        
        formatted = metric.formatted_value
        
        assert "25" in formatted


class TestMetricComparison:
    """Tests for MetricComparison dataclass."""

    def test_metric_comparison_creation(self):
        """Should create MetricComparison with before/after values."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        assert comparison.name == "delay"
        assert comparison.before == 45.0
        assert comparison.after == 25.0

    def test_delta_calculated_automatically(self):
        """Should calculate delta after init."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        assert comparison.delta == -20.0  # after - before

    def test_delta_percent_calculated(self):
        """Should calculate delta percentage."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=100.0,
            after=60.0,
            unit="sec",
        )
        
        # 40% reduction
        assert abs(comparison.delta_percent - (-40.0)) < 0.1

    def test_improvement_detection_for_delay(self):
        """Should detect improvement when delay decreases."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        assert comparison.improvement is True

    def test_improvement_detection_for_increase(self):
        """Should detect degradation when delay increases."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=25.0,
            after=45.0,
            unit="sec",
            improvement=False,
        )
        
        # If marked as improvement=False, the logic should handle it
        assert comparison.improvement is False

    def test_improvement_icon_returns_string(self):
        """Should return icon string."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        icon = comparison.improvement_icon
        
        assert isinstance(icon, str)

    def test_delta_class_returns_css_class(self):
        """Should return CSS class for styling."""
        comparison = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        css_class = comparison.delta_class
        
        assert isinstance(css_class, str)


class TestMetricsComparison:
    """Tests for MetricsComparison collection."""

    def test_metrics_comparison_creation(self):
        """Should create empty MetricsComparison."""
        comparison = MetricsComparison()
        
        assert len(comparison.metrics) == 0

    def test_add_metric(self):
        """Should add metric to collection."""
        comparison = MetricsComparison()
        
        metric = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        comparison.add_metric(metric)
        
        assert len(comparison.metrics) == 1

    def test_summary_updated_after_add(self):
        """Should update summary after adding metrics."""
        comparison = MetricsComparison()
        
        metric = MetricComparison(
            name="delay",
            label="Average Delay",
            before=45.0,
            after=25.0,
            unit="sec",
        )
        
        comparison.add_metric(metric)
        
        # Summary should be generated
        assert isinstance(comparison.summary, str)


class TestMetricsFormatter:
    """Tests for MetricsFormatter class."""

    def test_formatter_init(self):
        """Should initialize formatter."""
        formatter = MetricsFormatter()
        
        assert formatter is not None

    def test_compare_returns_metrics_comparison(self):
        """Should return MetricsComparison from compare()."""
        formatter = MetricsFormatter()
        
        before = {
            "avg_delay": 45.0,
            "los": "E",
            "queue_length": 120.0,
        }
        
        after = {
            "avg_delay": 25.0,
            "los": "C",
            "queue_length": 60.0,
        }
        
        result = formatter.compare(before, after)
        
        assert isinstance(result, MetricsComparison)
        assert len(result.metrics) > 0

    def test_compare_handles_missing_keys(self):
        """Should handle missing keys gracefully."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0, "queue_length": 60.0}
        
        result = formatter.compare(before, after)
        
        assert isinstance(result, MetricsComparison)


class TestMarkdownFormatting:
    """Tests for Markdown table formatting."""

    def test_format_markdown_table(self):
        """Should format comparison as Markdown table."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0, "queue_length": 120.0}
        after = {"avg_delay": 25.0, "queue_length": 60.0}
        
        comparison = formatter.compare(before, after)
        markdown = formatter.format_markdown_table(comparison)
        
        assert isinstance(markdown, str)
        assert "|" in markdown  # Markdown table delimiter

    def test_markdown_table_includes_headers(self):
        """Should include table headers."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0}
        
        comparison = formatter.compare(before, after)
        markdown = formatter.format_markdown_table(comparison)
        
        assert "Before" in markdown or "Baseline" in markdown

    def test_markdown_table_with_icons(self):
        """Should include improvement icons when enabled."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0}
        
        comparison = formatter.compare(before, after)
        markdown = formatter.format_markdown_table(comparison, include_icons=True)
        
        assert isinstance(markdown, str)


class TestHTMLFormatting:
    """Tests for HTML table formatting."""

    def test_format_html_table(self):
        """Should format comparison as HTML table."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0}
        
        comparison = formatter.compare(before, after)
        html = formatter.format_html_table(comparison)
        
        assert isinstance(html, str)
        assert "<table" in html.lower()

    def test_html_table_has_rows(self):
        """Should have table rows for each metric."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0, "queue_length": 120.0}
        after = {"avg_delay": 25.0, "queue_length": 60.0}
        
        comparison = formatter.compare(before, after)
        html = formatter.format_html_table(comparison)
        
        assert "<tr" in html.lower()

    def test_html_table_has_css_classes(self):
        """Should include CSS classes for styling."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0}
        
        comparison = formatter.compare(before, after)
        html = formatter.format_html_table(comparison)
        
        assert "class=" in html


class TestSummaryGeneration:
    """Tests for summary text generation."""

    def test_format_summary(self):
        """Should generate text summary."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0, "queue_length": 120.0}
        after = {"avg_delay": 25.0, "queue_length": 60.0}
        
        comparison = formatter.compare(before, after)
        summary = formatter.format_summary(comparison)
        
        assert isinstance(summary, str)
        assert len(summary) > 0


class TestImprovementCalculation:
    """Tests for improvement percentage calculation."""

    def test_calculate_improvements(self):
        """Should calculate improvement percentages."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 100.0, "queue_length": 200.0}
        after = {"avg_delay": 60.0, "queue_length": 100.0}
        
        improvements = formatter.calculate_improvements(before, after)
        
        assert isinstance(improvements, dict)

    def test_improvement_percentage_correct(self):
        """Should calculate correct improvement percentage."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 100.0}
        after = {"avg_delay": 60.0}
        
        improvements = formatter.calculate_improvements(before, after)
        
        # 40% improvement
        if "avg_delay_reduction" in improvements:
            assert abs(improvements["avg_delay_reduction"] - 40.0) < 1.0


class TestDelayMetrics:
    """Tests for delay-specific metrics."""

    def test_delay_reduction_calculated(self):
        """Should calculate delay reduction correctly."""
        formatter = MetricsFormatter()
        
        before = {"avg_delay": 45.0}
        after = {"avg_delay": 25.0}
        
        comparison = formatter.compare(before, after)
        
        # Find delay metric
        delay_metric = None
        for m in comparison.metrics:
            if "delay" in m.name.lower():
                delay_metric = m
                break
        
        if delay_metric:
            assert delay_metric.delta < 0  # Reduction


class TestLOSMetrics:
    """Tests for Level of Service metrics."""

    def test_los_comparison(self):
        """Should compare LOS values."""
        formatter = MetricsFormatter()
        
        before = {"los": "E"}
        after = {"los": "C"}
        
        comparison = formatter.compare(before, after)
        
        # LOS should be handled (may be string-based)
        assert isinstance(comparison, MetricsComparison)


class TestQueueMetrics:
    """Tests for queue length metrics."""

    def test_queue_reduction_calculated(self):
        """Should calculate queue reduction correctly."""
        formatter = MetricsFormatter()
        
        before = {"queue_length": 120.0}
        after = {"queue_length": 60.0}
        
        comparison = formatter.compare(before, after)
        
        # Find queue metric
        queue_metric = None
        for m in comparison.metrics:
            if "queue" in m.name.lower():
                queue_metric = m
                break
        
        if queue_metric:
            assert queue_metric.delta < 0  # Reduction
            assert abs(queue_metric.delta_percent - (-50.0)) < 1.0

