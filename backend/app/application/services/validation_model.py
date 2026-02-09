"""
AXIOM Urban V3.0 - 30-Day Validation Model

Generates phased implementation recommendations with plastic/paint trial periods.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class ValidationPhase:
    """A phase in the validation timeline."""
    phase_number: int
    name: str
    duration_days: int
    start_day: int
    end_day: int
    description: str
    activities: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)
    estimated_cost: float = 0.0
    reversible: bool = True
    
    @property
    def phase_label(self) -> str:
        """Get formatted phase label."""
        return f"Phase {self.phase_number}: {self.name} (Days {self.start_day}-{self.end_day})"


@dataclass
class SuccessMetric:
    """A metric to measure validation success."""
    name: str
    target_value: str
    measurement_method: str
    frequency: str = "Daily"
    baseline: Optional[str] = None


@dataclass
class ValidationPlan:
    """Complete 30-day validation plan."""
    design_type: str
    phases: list[ValidationPhase] = field(default_factory=list)
    success_metrics: list[SuccessMetric] = field(default_factory=list)
    total_days: int = 30
    total_cost: float = 0.0
    go_nogo_criteria: list[str] = field(default_factory=list)
    rollback_steps: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "design_type": self.design_type,
            "total_days": self.total_days,
            "total_cost": self.total_cost,
            "phases": [
                {
                    "phase_number": p.phase_number,
                    "name": p.name,
                    "duration_days": p.duration_days,
                    "start_day": p.start_day,
                    "end_day": p.end_day,
                    "activities": p.activities,
                    "success_criteria": p.success_criteria,
                    "materials": p.materials,
                    "estimated_cost": p.estimated_cost,
                }
                for p in self.phases
            ],
            "success_metrics": [
                {
                    "name": m.name,
                    "target_value": m.target_value,
                    "measurement_method": m.measurement_method,
                }
                for m in self.success_metrics
            ],
            "go_nogo_criteria": self.go_nogo_criteria,
            "rollback_steps": self.rollback_steps,
        }


class ValidationModelGenerator:
    """
    Generates 30-day validation recommendations.
    
    Creates phased implementation plans with:
    - Plastic/paint trial markings
    - Temporary signals and barriers
    - Success metrics and checkpoints
    - Go/No-Go decision criteria
    - Rollback procedures
    """
    
    # Standard phases for different design types
    PHASE_TEMPLATES = {
        "signal": [
            {
                "name": "Pre-Implementation Survey",
                "duration": 3,
                "description": "Collect baseline traffic data and notify stakeholders",
                "activities": [
                    "Video-record existing traffic patterns",
                    "Collect 48-hour turning movement counts",
                    "Notify local authorities and traffic police",
                    "Install temporary warning signs",
                ],
                "materials": ["Video cameras", "Traffic counters", "Advance warning signs"],
                "cost": 15000,
            },
            {
                "name": "Temporary Implementation",
                "duration": 14,
                "description": "Install temporary elements with plastic/paint markings",
                "activities": [
                    "Apply temporary thermoplastic markings",
                    "Install flexible delineator posts",
                    "Deploy temporary signal timing",
                    "Station traffic marshals for first 3 days",
                ],
                "materials": [
                    "Temporary thermoplastic paint",
                    "Flexible delineator posts",
                    "Traffic cones and barriers",
                    "Reflective tape",
                ],
                "cost": 75000,
            },
            {
                "name": "Observation & Adjustment",
                "duration": 10,
                "description": "Monitor performance and make adjustments",
                "activities": [
                    "Daily video review of traffic flow",
                    "Weekly delay measurements",
                    "Collect user feedback",
                    "Adjust signal timing as needed",
                    "Document issues and resolutions",
                ],
                "materials": ["Traffic monitoring equipment"],
                "cost": 20000,
            },
            {
                "name": "Decision & Reporting",
                "duration": 3,
                "description": "Evaluate results and prepare decision report",
                "activities": [
                    "Compare before/after metrics",
                    "Prepare validation report",
                    "Present to stakeholders",
                    "Decide on permanent implementation",
                ],
                "materials": ["None - office work"],
                "cost": 5000,
            },
        ],
        "roundabout": [
            {
                "name": "Pre-Implementation",
                "duration": 5,
                "description": "Baseline survey and stakeholder engagement",
                "activities": [
                    "Conduct turning movement survey",
                    "Hold public consultation meeting",
                    "Prepare temporary layout design",
                    "Obtain traffic police approval",
                ],
                "materials": ["Survey equipment", "Meeting venue"],
                "cost": 25000,
            },
            {
                "name": "Paint/Plastic Trial",
                "duration": 15,
                "description": "Install temporary roundabout with paint and plastic",
                "activities": [
                    "Paint temporary circulatory markings",
                    "Install rubber speed cushions",
                    "Place plastic bollards and drums",
                    "Deploy temporary signage",
                    "Station traffic police for first week",
                ],
                "materials": [
                    "Yellow/white traffic paint",
                    "Rubber speed cushions",
                    "Plastic drums and bollards",
                    "Temporary yield/entry signs",
                ],
                "cost": 150000,
            },
            {
                "name": "Monitoring",
                "duration": 7,
                "description": "Performance monitoring and public feedback",
                "activities": [
                    "Conduct delay studies",
                    "Survey user satisfaction",
                    "Document near-misses or issues",
                    "Refine geometry if needed",
                ],
                "materials": ["Survey forms", "Video equipment"],
                "cost": 20000,
            },
            {
                "name": "Go/No-Go Decision",
                "duration": 3,
                "description": "Final evaluation and recommendation",
                "activities": [
                    "Compile all monitoring data",
                    "Calculate cost-benefit",
                    "Prepare decision brief",
                    "Submit for approval",
                ],
                "materials": [],
                "cost": 5000,
            },
        ],
    }
    
    # Standard success metrics
    SUCCESS_METRICS = {
        "delay": SuccessMetric(
            name="Average Delay",
            target_value="<30% reduction from baseline",
            measurement_method="Floating car survey at AM/PM peaks",
            frequency="Weekly",
        ),
        "queue": SuccessMetric(
            name="Queue Length",
            target_value="<50m during peak hour",
            measurement_method="Video analysis of queue propagation",
            frequency="Daily",
        ),
        "safety": SuccessMetric(
            name="Safety Incidents",
            target_value="Zero serious incidents",
            measurement_method="Police reports and direct observation",
            frequency="Continuous",
        ),
        "compliance": SuccessMetric(
            name="Driver Compliance",
            target_value=">80% correct lane usage",
            measurement_method="Video analysis of vehicle paths",
            frequency="Weekly",
        ),
        "throughput": SuccessMetric(
            name="Throughput",
            target_value="Maintain or improve baseline",
            measurement_method="Turning movement counts",
            frequency="Weekly",
        ),
    }
    
    # Go/No-Go criteria
    GO_CRITERIA = [
        "Average delay reduced by at least 20%",
        "No increase in serious traffic incidents",
        "Driver compliance rate above 75%",
        "Positive feedback from majority of users surveyed",
        "Traffic police approval for permanent implementation",
    ]
    
    NOGO_CRITERIA = [
        "Any fatal or serious injury crash",
        "Delay increased by more than 10%",
        "Driver compliance rate below 50%",
        "Sustained public opposition from affected residents",
        "Unforeseen safety hazard identified",
    ]
    
    def __init__(self):
        """Initialize the generator."""
        pass
    
    def generate(
        self,
        design_type: str,
        location_name: str = "",
        custom_metrics: Optional[list[SuccessMetric]] = None,
    ) -> ValidationPlan:
        """
        Generate a 30-day validation plan.
        
        Args:
            design_type: Type of junction design (signal, roundabout, etc.)
            location_name: Location name for the plan
            custom_metrics: Optional custom success metrics
            
        Returns:
            ValidationPlan with phases and metrics
        """
        # Get phase template
        template_key = self._get_template_key(design_type)
        phases_template = self.PHASE_TEMPLATES.get(template_key, self.PHASE_TEMPLATES["signal"])
        
        # Build phases
        phases = []
        current_day = 1
        total_cost = 0.0
        
        for i, phase_def in enumerate(phases_template):
            start_day = current_day
            end_day = current_day + phase_def["duration"] - 1
            
            phase = ValidationPhase(
                phase_number=i + 1,
                name=phase_def["name"],
                duration_days=phase_def["duration"],
                start_day=start_day,
                end_day=end_day,
                description=phase_def["description"],
                activities=phase_def["activities"],
                success_criteria=self._get_phase_criteria(i),
                materials=phase_def.get("materials", []),
                estimated_cost=phase_def.get("cost", 0),
                reversible=i < len(phases_template) - 1,
            )
            phases.append(phase)
            current_day = end_day + 1
            total_cost += phase.estimated_cost
        
        # Build success metrics
        metrics = custom_metrics or [
            self.SUCCESS_METRICS["delay"],
            self.SUCCESS_METRICS["queue"],
            self.SUCCESS_METRICS["safety"],
            self.SUCCESS_METRICS["compliance"],
        ]
        
        # Build plan
        plan = ValidationPlan(
            design_type=design_type,
            phases=phases,
            success_metrics=metrics,
            total_days=current_day - 1,
            total_cost=total_cost,
            go_nogo_criteria=self.GO_CRITERIA + self.NOGO_CRITERIA[:2],
            rollback_steps=self._get_rollback_steps(design_type),
        )
        
        return plan
    
    def format_markdown(self, plan: ValidationPlan) -> str:
        """
        Format plan as Markdown.
        
        Args:
            plan: ValidationPlan to format
            
        Returns:
            Markdown string
        """
        lines = [
            f"## 30-Day Validation Plan: {plan.design_type.title()}",
            "",
            f"**Total Duration**: {plan.total_days} days",
            f"**Estimated Cost**: Rs {plan.total_cost:,.0f}",
            "",
            "### Phases",
            "",
        ]
        
        for phase in plan.phases:
            lines.append(f"#### {phase.phase_label}")
            lines.append(f"*{phase.description}*\n")
            
            lines.append("**Activities**:")
            for activity in phase.activities:
                lines.append(f"- {activity}")
            
            if phase.materials:
                lines.append(f"\n**Materials**: {', '.join(phase.materials)}")
            
            lines.append(f"\n**Estimated Cost**: Rs {phase.estimated_cost:,.0f}")
            lines.append("")
        
        lines.append("### Success Metrics")
        lines.append("")
        lines.append("| Metric | Target | Measurement | Frequency |")
        lines.append("|--------|--------|-------------|-----------|")
        for metric in plan.success_metrics:
            lines.append(f"| {metric.name} | {metric.target_value} | {metric.measurement_method} | {metric.frequency} |")
        
        lines.append("")
        lines.append("### Go/No-Go Criteria")
        lines.append("")
        for criterion in plan.go_nogo_criteria:
            lines.append(f"- {criterion}")
        
        lines.append("")
        lines.append("### Rollback Procedure")
        lines.append("")
        for step in plan.rollback_steps:
            lines.append(f"1. {step}")
        
        return "\n".join(lines)
    
    def format_html(self, plan: ValidationPlan) -> str:
        """
        Format plan as HTML for PDF reports.
        
        Args:
            plan: ValidationPlan to format
            
        Returns:
            HTML string
        """
        phase_cards = []
        for phase in plan.phases:
            activities = "".join(f"<li>{a}</li>" for a in phase.activities[:4])
            phase_cards.append(f"""
                <div class="validation-phase">
                    <div class="phase-header">
                        <span class="phase-number">{phase.phase_number}</span>
                        <span class="phase-name">{phase.name}</span>
                        <span class="phase-days">Days {phase.start_day}-{phase.end_day}</span>
                    </div>
                    <p class="phase-description">{phase.description}</p>
                    <ul class="phase-activities">{activities}</ul>
                    <div class="phase-cost">Rs {phase.estimated_cost:,.0f}</div>
                </div>
            """)
        
        metric_rows = "".join(f"""
            <tr>
                <td>{m.name}</td>
                <td>{m.target_value}</td>
                <td>{m.measurement_method}</td>
            </tr>
        """ for m in plan.success_metrics)
        
        return f"""
        <div class="validation-plan">
            <h2>30-Day Validation Plan</h2>
            <div class="plan-summary">
                <span><strong>Duration:</strong> {plan.total_days} days</span>
                <span><strong>Estimated Cost:</strong> Rs {plan.total_cost:,.0f}</span>
            </div>
            
            <h3>Implementation Phases</h3>
            <div class="phases-container">
                {"".join(phase_cards)}
            </div>
            
            <h3>Success Metrics</h3>
            <table class="metrics-table">
                <thead>
                    <tr><th>Metric</th><th>Target</th><th>Measurement</th></tr>
                </thead>
                <tbody>{metric_rows}</tbody>
            </table>
            
            <div class="validation-note">
                <strong>Note:</strong> This is a reversible trial using temporary materials.
                All elements can be removed within 24 hours if the trial is unsuccessful.
            </div>
        </div>
        """
    
    def _get_template_key(self, design_type: str) -> str:
        """Map design type to template key."""
        dt_lower = design_type.lower()
        if "roundabout" in dt_lower or "turbo" in dt_lower:
            return "roundabout"
        return "signal"
    
    def _get_phase_criteria(self, phase_index: int) -> list[str]:
        """Get success criteria for a phase."""
        criteria = [
            ["Baseline data collected", "Stakeholders notified", "Approvals obtained"],
            ["All temporary elements installed", "Traffic marshals briefed", "Public notices displayed"],
            ["No safety incidents", "Delay within targets", "User feedback collected"],
            ["Report completed", "Decision made", "Next steps identified"],
        ]
        return criteria[min(phase_index, len(criteria) - 1)]
    
    def _get_rollback_steps(self, design_type: str) -> list[str]:
        """Get rollback steps for a design type."""
        return [
            "Notify traffic police 24 hours in advance",
            "Schedule rollback during off-peak hours (10 PM - 6 AM)",
            "Remove all temporary signage and barriers",
            "Remove temporary markings (water-soluble paint) or cover with original markings",
            "Restore original signal timing",
            "Conduct post-rollback traffic observation for 1 hour",
            "Document lessons learned for future trials",
        ]
