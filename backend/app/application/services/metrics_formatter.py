"""
AXIOM Urban V3.0 - Before/After Metrics Formatter

Formats traffic metrics for comparison between baseline and proposed states.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class MetricValue:
    """A single metric value with label and unit."""
    name: str
    value: float
    unit: str
    label: str = ""
    description: str = ""
    is_improvement: bool = True  # True if lower is better
    
    @property
    def formatted_value(self) -> str:
        """Format the value with unit."""
        if self.unit == "%":
            return f"{self.value:.1f}%"
        elif self.unit == "s":
            return f"{self.value:.1f}s"
        elif self.unit == "vph":
            return f"{self.value:,.0f} vph"
        elif self.unit == "score":
            return f"{self.value:.0f}/100"
        else:
            return f"{self.value:.2f} {self.unit}"


@dataclass
class MetricComparison:
    """Comparison of a metric between before and after states."""
    name: str
    label: str
    before: float
    after: float
    unit: str
    delta: float = 0.0
    delta_percent: float = 0.0
    improvement: bool = True
    description: str = ""
    
    def __post_init__(self):
        """Calculate delta values."""
        self.delta = self.after - self.before
        if self.before != 0:
            self.delta_percent = (self.delta / self.before) * 100
        else:
            self.delta_percent = 0.0 if self.after == 0 else 100.0
    
    @property
    def improvement_icon(self) -> str:
        """Get icon indicating improvement or degradation."""
        if self.improvement:
            return "✅" if self.delta <= 0 else "⚠️"
        else:
            return "✅" if self.delta >= 0 else "⚠️"
    
    @property
    def delta_class(self) -> str:
        """Get CSS class for delta display."""
        if self.improvement:
            return "positive" if self.delta <= 0 else "negative"
        else:
            return "positive" if self.delta >= 0 else "negative"


@dataclass
class MetricsComparison:
    """Complete comparison of all metrics."""
    metrics: list[MetricComparison] = field(default_factory=list)
    summary: str = ""
    overall_improvement: float = 0.0
    
    def add_metric(self, metric: MetricComparison) -> None:
        """Add a metric to the comparison."""
        self.metrics.append(metric)
        self._update_summary()
    
    def _update_summary(self) -> None:
        """Update the summary based on metrics."""
        improvements = [m for m in self.metrics if (
            (m.improvement and m.delta < 0) or 
            (not m.improvement and m.delta > 0)
        )]
        self.overall_improvement = (len(improvements) / len(self.metrics)) * 100 if self.metrics else 0


class MetricsFormatter:
    """
    Formats traffic analysis metrics for reports.
    
    Creates before/after comparisons with:
    - Delay reduction
    - Level of Service improvement
    - Capacity utilization
    - Queue length reduction
    - Speed improvement
    """
    
    # Standard metrics definitions
    METRIC_DEFINITIONS = {
        "avg_delay": {
            "label": "Average Delay",
            "unit": "s",
            "is_lower_better": True,
            "description": "Average vehicle delay at junction",
        },
        "max_delay": {
            "label": "Maximum Delay",
            "unit": "s",
            "is_lower_better": True,
            "description": "Peak delay during congested periods",
        },
        "los": {
            "label": "Level of Service",
            "unit": "grade",
            "is_lower_better": True,  # A=1, F=6
            "description": "HCM Level of Service grade",
        },
        "capacity_utilization": {
            "label": "Capacity Utilization",
            "unit": "%",
            "is_lower_better": True,
            "description": "Percentage of capacity used",
        },
        "queue_length": {
            "label": "Queue Length",
            "unit": "m",
            "is_lower_better": True,
            "description": "Average queue length per approach",
        },
        "throughput": {
            "label": "Throughput",
            "unit": "vph",
            "is_lower_better": False,
            "description": "Vehicles per hour processed",
        },
        "avg_speed": {
            "label": "Average Speed",
            "unit": "km/h",
            "is_lower_better": False,
            "description": "Average travel speed through junction",
        },
        "friction_coefficient": {
            "label": "Friction Coefficient",
            "unit": "",
            "is_lower_better": True,
            "description": "Measure of traffic friction/conflict",
        },
        "bottleneck_severity": {
            "label": "Bottleneck Severity",
            "unit": "score",
            "is_lower_better": True,
            "description": "Severity of identified bottlenecks (0-100)",
        },
        "compliance_score": {
            "label": "IRC Compliance",
            "unit": "score",
            "is_lower_better": False,
            "description": "Compliance with IRC standards (0-100)",
        },
    }
    
    # Level of Service mapping
    LOS_MAP = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6}
    LOS_REVERSE = {v: k for k, v in LOS_MAP.items()}
    
    def __init__(self):
        """Initialize the metrics formatter."""
        pass
    
    def compare(
        self,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> MetricsComparison:
        """
        Compare before and after metrics.
        
        Args:
            before: Baseline metrics dictionary
            after: Proposed metrics dictionary
            
        Returns:
            MetricsComparison with all metrics
        """
        comparison = MetricsComparison()
        
        for metric_name, definition in self.METRIC_DEFINITIONS.items():
            if metric_name in before and metric_name in after:
                before_val = self._normalize_value(metric_name, before[metric_name])
                after_val = self._normalize_value(metric_name, after[metric_name])
                
                metric = MetricComparison(
                    name=metric_name,
                    label=definition["label"],
                    before=before_val,
                    after=after_val,
                    unit=definition["unit"],
                    improvement=definition["is_lower_better"],
                    description=definition["description"],
                )
                comparison.add_metric(metric)
        
        comparison.summary = self._generate_summary(comparison)
        return comparison
    
    def format_markdown_table(
        self,
        comparison: MetricsComparison,
        include_icons: bool = True,
    ) -> str:
        """
        Format comparison as Markdown table.
        
        Args:
            comparison: MetricsComparison to format
            include_icons: Include improvement icons
            
        Returns:
            Markdown table string
        """
        lines = [
            "| Metric | Before | After | Change | % |",
            "|--------|--------|-------|--------|---|",
        ]
        
        for m in comparison.metrics:
            before_fmt = self._format_value(m.before, m.unit, m.name)
            after_fmt = self._format_value(m.after, m.unit, m.name)
            delta_fmt = f"{m.delta:+.1f}" if abs(m.delta) < 1000 else f"{m.delta:+,.0f}"
            pct_fmt = f"{m.delta_percent:+.1f}%"
            
            icon = f" {m.improvement_icon}" if include_icons else ""
            lines.append(f"| {m.label} | {before_fmt} | {after_fmt} | {delta_fmt}{icon} | {pct_fmt} |")
        
        return "\n".join(lines)
    
    def format_html_table(
        self,
        comparison: MetricsComparison,
    ) -> str:
        """
        Format comparison as HTML table for PDF reports.
        
        Args:
            comparison: MetricsComparison to format
            
        Returns:
            HTML table string
        """
        rows = []
        for m in comparison.metrics:
            before_fmt = self._format_value(m.before, m.unit, m.name)
            after_fmt = self._format_value(m.after, m.unit, m.name)
            delta_fmt = f"{m.delta:+.1f}" if abs(m.delta) < 1000 else f"{m.delta:+,.0f}"
            pct_fmt = f"{m.delta_percent:+.1f}%"
            
            css_class = m.delta_class
            rows.append(f"""
                <tr>
                    <td>{m.label}</td>
                    <td class="metric-before">{before_fmt}</td>
                    <td class="metric-after">{after_fmt}</td>
                    <td class="metric-delta {css_class}">{delta_fmt}</td>
                    <td class="metric-percent {css_class}">{pct_fmt}</td>
                </tr>
            """)
        
        return f"""
        <table class="metrics-comparison">
            <thead>
                <tr>
                    <th>Metric</th>
                    <th>Before</th>
                    <th>After</th>
                    <th>Change</th>
                    <th>%</th>
                </tr>
            </thead>
            <tbody>
                {"".join(rows)}
            </tbody>
        </table>
        """
    
    def format_summary(self, comparison: MetricsComparison) -> str:
        """
        Generate a text summary of the comparison.
        
        Args:
            comparison: MetricsComparison
            
        Returns:
            Summary text
        """
        return comparison.summary
    
    def calculate_improvements(
        self,
        before: dict[str, Any],
        after: dict[str, Any],
    ) -> dict[str, float]:
        """
        Calculate improvement percentages for key metrics.
        
        Args:
            before: Baseline metrics
            after: Proposed metrics
            
        Returns:
            Dict of metric name to improvement percentage
        """
        improvements = {}
        
        for metric_name in ["avg_delay", "queue_length", "bottleneck_severity", "friction_coefficient"]:
            if metric_name in before and metric_name in after:
                if before[metric_name] != 0:
                    reduction = ((before[metric_name] - after[metric_name]) / before[metric_name]) * 100
                    improvements[f"{metric_name}_reduction"] = max(0, reduction)
        
        for metric_name in ["throughput", "avg_speed", "compliance_score"]:
            if metric_name in before and metric_name in after:
                if before[metric_name] != 0:
                    increase = ((after[metric_name] - before[metric_name]) / before[metric_name]) * 100
                    improvements[f"{metric_name}_increase"] = max(0, increase)
        
        return improvements
    
    def _normalize_value(self, metric_name: str, value: Any) -> float:
        """Normalize value to float."""
        if metric_name == "los" and isinstance(value, str):
            return float(self.LOS_MAP.get(value.upper(), 3))
        return float(value)
    
    def _format_value(self, value: float, unit: str, metric_name: str = "") -> str:
        """Format a value with its unit."""
        if metric_name == "los":
            los_grade = self.LOS_REVERSE.get(int(value), "C")
            return f"LOS {los_grade}"
        elif unit == "%":
            return f"{value:.1f}%"
        elif unit == "s":
            return f"{value:.1f}s"
        elif unit == "vph":
            return f"{value:,.0f}"
        elif unit == "m":
            return f"{value:.0f}m"
        elif unit == "km/h":
            return f"{value:.1f}"
        elif unit == "score":
            return f"{value:.0f}"
        else:
            return f"{value:.2f}"
    
    def _generate_summary(self, comparison: MetricsComparison) -> str:
        """Generate a textual summary of the comparison."""
        improved = []
        degraded = []
        
        for m in comparison.metrics:
            is_better = (m.improvement and m.delta < 0) or (not m.improvement and m.delta > 0)
            if is_better:
                improved.append(f"{m.label} ({abs(m.delta_percent):.1f}% improvement)")
            elif m.delta != 0:
                degraded.append(f"{m.label}")
        
        summary_parts = []
        if improved:
            summary_parts.append(f"Improvements: {', '.join(improved[:3])}")
        if degraded:
            summary_parts.append(f"Trade-offs: {', '.join(degraded[:2])}")
        
        overall = f"Overall: {comparison.overall_improvement:.0f}% of metrics improved"
        summary_parts.append(overall)
        
        return ". ".join(summary_parts) + "."
