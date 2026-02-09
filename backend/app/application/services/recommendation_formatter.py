"""
AXIOM Urban V3.0 - Recommendation Formatter

Formats recommendations with methodology explanations and cost-benefit analysis.
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class RecommendationPriority(Enum):
    """Priority levels for recommendations."""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    
    @property
    def label(self) -> str:
        """Get human-readable label."""
        return {
            1: "Critical - Immediate Action Required",
            2: "High - Within 30 Days",
            3: "Medium - Within 90 Days",
            4: "Low - Future Consideration",
        }.get(self.value, "Medium")
    
    @property
    def css_class(self) -> str:
        """Get CSS class for styling."""
        return self.name.lower()


class RecommendationType(Enum):
    """Types of recommendations."""
    SAFETY = "safety"
    CAPACITY = "capacity"
    COMPLIANCE = "compliance"
    EFFICIENCY = "efficiency"
    PEDESTRIAN = "pedestrian"
    SIGNALING = "signaling"
    GEOMETRY = "geometry"
    COST_SAVING = "cost_saving"


@dataclass
class Recommendation:
    """A single recommendation with full details."""
    id: str
    title: str
    description: str
    priority: RecommendationPriority
    rec_type: RecommendationType
    
    # Methodology and reasoning
    methodology: str = ""
    reasoning: str = ""
    evidence: list[str] = field(default_factory=list)
    
    # Cost-benefit
    estimated_cost: Optional[float] = None
    estimated_benefit: Optional[str] = None
    cost_benefit_ratio: Optional[float] = None
    payback_period: Optional[str] = None
    
    # Implementation
    implementation_steps: list[str] = field(default_factory=list)
    required_approvals: list[str] = field(default_factory=list)
    timeline: Optional[str] = None
    
    # References
    irc_references: list[str] = field(default_factory=list)
    intl_references: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority.name,
            "priority_label": self.priority.label,
            "type": self.rec_type.value,
            "methodology": self.methodology,
            "reasoning": self.reasoning,
            "evidence": self.evidence,
            "estimated_cost": self.estimated_cost,
            "estimated_benefit": self.estimated_benefit,
            "cost_benefit_ratio": self.cost_benefit_ratio,
            "implementation_steps": self.implementation_steps,
            "timeline": self.timeline,
            "irc_references": self.irc_references,
        }


@dataclass
class FormattedRecommendations:
    """Collection of formatted recommendations."""
    recommendations: list[Recommendation] = field(default_factory=list)
    summary: str = ""
    total_estimated_cost: float = 0.0
    
    def add(self, rec: Recommendation) -> None:
        """Add a recommendation."""
        self.recommendations.append(rec)
        if rec.estimated_cost:
            self.total_estimated_cost += rec.estimated_cost
    
    def by_priority(self) -> list[Recommendation]:
        """Sort by priority (critical first)."""
        return sorted(self.recommendations, key=lambda r: r.priority.value)
    
    def by_type(self, rec_type: RecommendationType) -> list[Recommendation]:
        """Filter by type."""
        return [r for r in self.recommendations if r.rec_type == rec_type]


class RecommendationFormatter:
    """
    Formats analysis recommendations with methodology and reasoning.
    
    Enhances raw recommendations with:
    - Detailed methodology explanations
    - Cost-benefit analysis
    - Implementation steps
    - IRC/international references
    """
    
    # Standard methodologies by type
    METHODOLOGIES = {
        RecommendationType.SAFETY: (
            "Safety assessment conducted per IRC:SP:88-2019 Road Safety Audit Manual. "
            "Crash risk factors identified using Road Safety Inspection guidelines."
        ),
        RecommendationType.CAPACITY: (
            "Capacity analysis performed using HCM 6th Edition methodology. "
            "V/C ratios calculated for all movements and critical lane groups identified."
        ),
        RecommendationType.COMPLIANCE: (
            "Compliance evaluated against IRC:67 (Urban Roads), IRC:93 (Geometric Design), "
            "and IRC:86 (Signalized Intersections) standards."
        ),
        RecommendationType.EFFICIENCY: (
            "Efficiency metrics derived from floating car data and signal timing optimization. "
            "Webster's formula applied for optimal cycle length calculation."
        ),
        RecommendationType.PEDESTRIAN: (
            "Pedestrian level of service assessed per IRC:103-2012 guidelines. "
            "Crossing demand estimated from land use and transit proximity."
        ),
        RecommendationType.SIGNALING: (
            "Signal timing optimization using Webster's method and MUTCD guidelines. "
            "Phase sequence optimized for minimum total delay."
        ),
        RecommendationType.GEOMETRY: (
            "Geometric analysis per IRC:SP:41 (At-Grade Intersections) and "
            "IRC:73 (Geometric Design) with sight distance verification."
        ),
        RecommendationType.COST_SAVING: (
            "Cost analysis using state PWD DSR rates adjusted for inflation. "
            "Benefit calculation includes delay reduction and safety improvements."
        ),
    }
    
    # Standard implementation steps by type
    IMPLEMENTATION_STEPS = {
        RecommendationType.SAFETY: [
            "Conduct detailed road safety audit",
            "Prepare safety improvement report",
            "Submit for traffic police NOC",
            "Implement high-priority measures",
            "Monitor crash data post-implementation",
        ],
        RecommendationType.SIGNALING: [
            "Prepare signal timing plan",
            "Coordinate with traffic control center",
            "Program controller with new timings",
            "Conduct trial run (30 days)",
            "Fine-tune based on field observations",
        ],
        RecommendationType.GEOMETRY: [
            "Prepare detailed engineering drawings",
            "Obtain land acquisition (if needed)",
            "Get NOCs from utilities",
            "Award construction contract",
            "Execute civil works",
            "Complete road markings and signage",
        ],
    }
    
    def __init__(self):
        """Initialize the formatter."""
        pass
    
    def format(
        self,
        raw_recommendations: list[dict[str, Any]],
        cost_estimates: Optional[dict[str, float]] = None,
    ) -> FormattedRecommendations:
        """
        Format raw recommendations with full details.
        
        Args:
            raw_recommendations: List of raw recommendation dictionaries
            cost_estimates: Optional cost estimates by recommendation ID
            
        Returns:
            FormattedRecommendations with enhanced details
        """
        formatted = FormattedRecommendations()
        
        for i, raw in enumerate(raw_recommendations):
            rec = self._enhance_recommendation(raw, i, cost_estimates)
            formatted.add(rec)
        
        formatted.summary = self._generate_summary(formatted)
        return formatted
    
    def format_markdown(
        self,
        recommendations: FormattedRecommendations,
        include_cost: bool = True,
        max_items: int = 10,
    ) -> str:
        """
        Format recommendations as Markdown.
        
        Args:
            recommendations: FormattedRecommendations to format
            include_cost: Include cost estimates
            max_items: Maximum items to include
            
        Returns:
            Markdown string
        """
        lines = ["## Recommendations\n"]
        
        for rec in recommendations.by_priority()[:max_items]:
            lines.append(f"### {rec.id}: {rec.title}")
            lines.append(f"**Priority**: {rec.priority.label}")
            lines.append(f"**Type**: {rec.rec_type.value.title()}\n")
            lines.append(rec.description)
            
            if rec.reasoning:
                lines.append(f"\n**Reasoning**: {rec.reasoning}")
            
            if rec.methodology:
                lines.append(f"\n**Methodology**: {rec.methodology}")
            
            if include_cost and rec.estimated_cost:
                lines.append(f"\n**Estimated Cost**: Rs {rec.estimated_cost:,.0f}")
                if rec.estimated_benefit:
                    lines.append(f"**Expected Benefit**: {rec.estimated_benefit}")
            
            if rec.implementation_steps:
                lines.append("\n**Implementation Steps**:")
                for j, step in enumerate(rec.implementation_steps, 1):
                    lines.append(f"{j}. {step}")
            
            if rec.irc_references:
                lines.append(f"\n**References**: {', '.join(rec.irc_references)}")
            
            lines.append("\n---\n")
        
        if include_cost:
            lines.append(f"\n**Total Estimated Cost**: Rs {recommendations.total_estimated_cost:,.0f}")
        
        return "\n".join(lines)
    
    def format_html(
        self,
        recommendations: FormattedRecommendations,
        max_items: int = 5,
    ) -> str:
        """
        Format recommendations as HTML for PDF reports.
        
        Args:
            recommendations: FormattedRecommendations to format
            max_items: Maximum items to include
            
        Returns:
            HTML string
        """
        items = []
        for rec in recommendations.by_priority()[:max_items]:
            cost_html = ""
            if rec.estimated_cost:
                cost_html = f'<div class="rec-cost">Estimated Cost: Rs {rec.estimated_cost:,.0f}</div>'
            
            steps_html = ""
            if rec.implementation_steps:
                steps = "".join(f"<li>{s}</li>" for s in rec.implementation_steps[:4])
                steps_html = f'<ol class="rec-steps">{steps}</ol>'
            
            items.append(f"""
                <div class="recommendation priority-{rec.priority.css_class}">
                    <div class="rec-header">
                        <span class="rec-id">{rec.id}</span>
                        <span class="rec-title">{rec.title}</span>
                        <span class="rec-priority">{rec.priority.name}</span>
                    </div>
                    <div class="rec-body">
                        <p class="rec-description">{rec.description}</p>
                        <p class="rec-reasoning"><strong>Reasoning:</strong> {rec.reasoning}</p>
                        {cost_html}
                        {steps_html}
                    </div>
                </div>
            """)
        
        return f"""
        <div class="recommendations-section">
            <h2>Recommendations</h2>
            {"".join(items)}
            <div class="rec-total-cost">
                <strong>Total Estimated Cost:</strong> Rs {recommendations.total_estimated_cost:,.0f}
            </div>
        </div>
        """
    
    def _enhance_recommendation(
        self,
        raw: dict[str, Any],
        index: int,
        cost_estimates: Optional[dict[str, float]],
    ) -> Recommendation:
        """Enhance a raw recommendation with methodology and details."""
        # Determine type
        rec_type = self._determine_type(raw)
        
        # Determine priority
        priority = self._determine_priority(raw)
        
        # Get methodology
        methodology = self.METHODOLOGIES.get(rec_type, "")
        
        # Get implementation steps
        impl_steps = raw.get("implementation_steps") or self.IMPLEMENTATION_STEPS.get(rec_type, [])
        
        # Get cost estimate
        rec_id = raw.get("id") or f"R{index + 1}"
        estimated_cost = None
        if cost_estimates and rec_id in cost_estimates:
            estimated_cost = cost_estimates[rec_id]
        elif "estimated_cost" in raw:
            estimated_cost = raw["estimated_cost"]
        
        return Recommendation(
            id=rec_id,
            title=raw.get("title", raw.get("type", "Recommendation")),
            description=raw.get("description", raw.get("message", "")),
            priority=priority,
            rec_type=rec_type,
            methodology=methodology,
            reasoning=raw.get("reasoning", self._generate_reasoning(raw, rec_type)),
            evidence=raw.get("evidence", []),
            estimated_cost=estimated_cost,
            estimated_benefit=raw.get("benefit"),
            implementation_steps=impl_steps[:5],
            irc_references=raw.get("irc_references", self._get_references(rec_type)),
        )
    
    def _determine_type(self, raw: dict[str, Any]) -> RecommendationType:
        """Determine recommendation type from raw data."""
        type_str = raw.get("type", "").lower()
        
        type_mapping = {
            "safety": RecommendationType.SAFETY,
            "capacity": RecommendationType.CAPACITY,
            "compliance": RecommendationType.COMPLIANCE,
            "violation": RecommendationType.COMPLIANCE,
            "efficiency": RecommendationType.EFFICIENCY,
            "pedestrian": RecommendationType.PEDESTRIAN,
            "signal": RecommendationType.SIGNALING,
            "signaling": RecommendationType.SIGNALING,
            "geometry": RecommendationType.GEOMETRY,
            "geometric": RecommendationType.GEOMETRY,
        }
        
        for key, rec_type in type_mapping.items():
            if key in type_str:
                return rec_type
        
        return RecommendationType.EFFICIENCY
    
    def _determine_priority(self, raw: dict[str, Any]) -> RecommendationPriority:
        """Determine priority from raw data."""
        severity = raw.get("severity", raw.get("priority", "medium")).lower()
        
        if severity in ["critical", "urgent"]:
            return RecommendationPriority.CRITICAL
        elif severity in ["high", "major"]:
            return RecommendationPriority.HIGH
        elif severity in ["low", "minor"]:
            return RecommendationPriority.LOW
        else:
            return RecommendationPriority.MEDIUM
    
    def _generate_reasoning(
        self,
        raw: dict[str, Any],
        rec_type: RecommendationType,
    ) -> str:
        """Generate reasoning text."""
        base_reasoning = {
            RecommendationType.SAFETY: "Current conditions pose elevated crash risk.",
            RecommendationType.CAPACITY: "Capacity analysis indicates demand exceeds supply.",
            RecommendationType.COMPLIANCE: "Does not meet current IRC standards.",
            RecommendationType.EFFICIENCY: "Optimization can reduce delays significantly.",
            RecommendationType.PEDESTRIAN: "Pedestrian safety and accessibility needs improvement.",
            RecommendationType.SIGNALING: "Signal timing can be optimized for better flow.",
            RecommendationType.GEOMETRY: "Geometric modifications will improve safety and capacity.",
        }
        return raw.get("reasoning") or base_reasoning.get(rec_type, "")
    
    def _get_references(self, rec_type: RecommendationType) -> list[str]:
        """Get relevant IRC references for a recommendation type."""
        refs = {
            RecommendationType.SAFETY: ["IRC:SP:88-2019", "IRC:SP:55-2014"],
            RecommendationType.CAPACITY: ["IRC:106-1990", "HCM 6th Edition"],
            RecommendationType.COMPLIANCE: ["IRC:67-2012", "IRC:93-1985"],
            RecommendationType.PEDESTRIAN: ["IRC:103-2012", "IRC:SP:12-2015"],
            RecommendationType.SIGNALING: ["IRC:93-1985", "IRC:SP:41-1994"],
            RecommendationType.GEOMETRY: ["IRC:73-1980", "IRC:SP:41-1994"],
        }
        return refs.get(rec_type, ["IRC:67-2012"])
    
    def _generate_summary(self, formatted: FormattedRecommendations) -> str:
        """Generate summary of recommendations."""
        critical = len([r for r in formatted.recommendations if r.priority == RecommendationPriority.CRITICAL])
        high = len([r for r in formatted.recommendations if r.priority == RecommendationPriority.HIGH])
        
        parts = [f"{len(formatted.recommendations)} recommendations identified"]
        if critical:
            parts.append(f"{critical} critical")
        if high:
            parts.append(f"{high} high priority")
        if formatted.total_estimated_cost:
            parts.append(f"total estimated cost Rs {formatted.total_estimated_cost:,.0f}")
        
        return ". ".join(parts) + "."
