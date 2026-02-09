"""
AXIOM Urban V2.0 - Agent Stages

Defines the analysis stages for the agent state machine.
Supports both the legacy 8-stage pipeline and the new
iterative design exploration flow.
"""

from enum import Enum, auto
from typing import Optional


class Stage(Enum):
    """
    Analysis pipeline stages.

    The agent progresses through these stages in order,
    with DONE or FAILED as terminal states.
    """

    INIT = auto()
    VALIDATION = auto()           # Tier 0: data completeness check
    OSM_FETCH = auto()
    BASELINE = auto()              # Establish do-nothing baseline
    PHYSICS_BASELINE = auto()
    BRAESS_ANALYSIS = auto()
    DESIGN_EXPLORATION = auto()    # Iterative multi-design evaluation
    SUMO_DETAILED = auto()         # SUMO microsim on top candidates
    DESIGN_COMPARISON = auto()     # Compare designs against baseline
    GEOMETRY_DESIGN = auto()
    COMPLIANCE = auto()
    TRIAL_PLANNING = auto()        # 30-day commuter trial plan
    REPORT = auto()
    DONE = auto()
    FAILED = auto()  # Terminal error state

    @classmethod
    def progress_percent(cls, stage: "Stage") -> int:
        """
        Get progress percentage for a stage.

        Args:
            stage: Current stage

        Returns:
            Progress percentage (0-100)
        """
        progress_map = {
            cls.INIT: 0,
            cls.VALIDATION: 4,
            cls.OSM_FETCH: 8,
            cls.BASELINE: 15,
            cls.PHYSICS_BASELINE: 22,
            cls.BRAESS_ANALYSIS: 30,
            cls.DESIGN_EXPLORATION: 40,
            cls.SUMO_DETAILED: 52,
            cls.DESIGN_COMPARISON: 60,
            cls.GEOMETRY_DESIGN: 68,
            cls.COMPLIANCE: 75,
            cls.TRIAL_PLANNING: 82,
            cls.REPORT: 90,
            cls.DONE: 100,
            cls.FAILED: 100,
        }
        return progress_map.get(stage, 0)

    @classmethod
    def is_terminal(cls, stage: "Stage") -> bool:
        """Check if stage is terminal (DONE or FAILED)."""
        return stage in {cls.DONE, cls.FAILED}

    @classmethod
    def next_stage(cls, current: "Stage") -> Optional["Stage"]:
        """
        Get the next stage in the pipeline.

        Args:
            current: Current stage

        Returns:
            Next stage, or None if terminal
        """
        order = [
            cls.INIT,
            cls.VALIDATION,
            cls.OSM_FETCH,
            cls.BASELINE,
            cls.PHYSICS_BASELINE,
            cls.BRAESS_ANALYSIS,
            cls.DESIGN_EXPLORATION,
            cls.SUMO_DETAILED,
            cls.DESIGN_COMPARISON,
            cls.GEOMETRY_DESIGN,
            cls.COMPLIANCE,
            cls.TRIAL_PLANNING,
            cls.REPORT,
            cls.DONE,
        ]

        if current in {cls.DONE, cls.FAILED}:
            return None

        try:
            idx = order.index(current)
            if idx < len(order) - 1:
                return order[idx + 1]
        except ValueError:
            pass

        return None

    @classmethod
    def from_string(cls, name: str) -> Optional["Stage"]:
        """Get stage from string name."""
        try:
            return cls[name.upper()]
        except KeyError:
            return None

    @property
    def display_name(self) -> str:
        """Human-readable stage name."""
        names = {
            Stage.INIT: "Initializing",
            Stage.VALIDATION: "Validating Input Data",
            Stage.OSM_FETCH: "Fetching Road Network",
            Stage.BASELINE: "Establishing Baseline",
            Stage.PHYSICS_BASELINE: "Calculating Traffic Physics",
            Stage.BRAESS_ANALYSIS: "Detecting Paradox Risk",
            Stage.DESIGN_EXPLORATION: "Exploring Design Alternatives",
            Stage.SUMO_DETAILED: "Running SUMO Microsimulation",
            Stage.DESIGN_COMPARISON: "Comparing Designs vs Baseline",
            Stage.GEOMETRY_DESIGN: "Generating Geometry",
            Stage.COMPLIANCE: "Verifying Compliance",
            Stage.TRIAL_PLANNING: "Creating Trial Plan",
            Stage.REPORT: "Generating Report",
            Stage.DONE: "Complete",
            Stage.FAILED: "Failed",
        }
        return names.get(self, self.name)

    @property
    def description(self) -> str:
        """Detailed stage description."""
        descriptions = {
            Stage.INIT: "Setting up analysis parameters and validating input",
            Stage.VALIDATION: "Checking corridor data completeness, traffic data sufficiency, and trust scores",
            Stage.OSM_FETCH: "Fetching road network topology from OpenStreetMap",
            Stage.BASELINE: "Computing do-nothing baseline metrics from existing corridor",
            Stage.PHYSICS_BASELINE: "Running LWR shockwave model for traffic flow analysis",
            Stage.BRAESS_ANALYSIS: "Detecting Braess's paradox risk using Frank-Wolfe equilibrium",
            Stage.DESIGN_EXPLORATION: "Evaluating 14+ junction types via tiered simulation",
            Stage.SUMO_DETAILED: "Running SUMO microsimulation on top design candidates",
            Stage.DESIGN_COMPARISON: "Computing delta metrics between designs and baseline",
            Stage.GEOMETRY_DESIGN: "Generating SVG visualizations for junction redesigns",
            Stage.COMPLIANCE: "Verifying designs against IRC:106 and IRC:119 standards",
            Stage.TRIAL_PLANNING: "Creating 30-day phased commuter trial plan",
            Stage.REPORT: "Compiling final analysis report with recommendations",
            Stage.DONE: "Analysis complete",
            Stage.FAILED: "Analysis failed with error",
        }
        return descriptions.get(self, "")

    @property
    def tool_name(self) -> Optional[str]:
        """Get the tool name associated with this stage."""
        tool_map = {
            Stage.VALIDATION: "validate_corridor_data",
            Stage.OSM_FETCH: "fetch_osm_topology",
            Stage.BASELINE: "compute_baseline",
            Stage.PHYSICS_BASELINE: "calculate_lwr_shockwaves",
            Stage.BRAESS_ANALYSIS: "detect_braess_paradox",
            Stage.DESIGN_EXPLORATION: "evaluate_design_batch",
            Stage.SUMO_DETAILED: "run_sumo_detailed",
            Stage.DESIGN_COMPARISON: "compare_designs",
            Stage.GEOMETRY_DESIGN: "generate_geometry_svg",
            Stage.COMPLIANCE: "verify_irc_compliance",
            Stage.TRIAL_PLANNING: "generate_trial_plan",
            Stage.REPORT: "generate_report",
        }
        return tool_map.get(self)


# Stage transition rules
STAGE_TRANSITIONS = {
    Stage.INIT: [Stage.VALIDATION, Stage.FAILED],
    Stage.VALIDATION: [Stage.OSM_FETCH, Stage.FAILED],
    Stage.OSM_FETCH: [Stage.BASELINE, Stage.FAILED],
    Stage.BASELINE: [Stage.PHYSICS_BASELINE, Stage.FAILED],
    Stage.PHYSICS_BASELINE: [Stage.BRAESS_ANALYSIS, Stage.FAILED],
    Stage.BRAESS_ANALYSIS: [Stage.DESIGN_EXPLORATION, Stage.FAILED],
    Stage.DESIGN_EXPLORATION: [Stage.SUMO_DETAILED, Stage.FAILED],
    Stage.SUMO_DETAILED: [Stage.DESIGN_COMPARISON, Stage.FAILED],
    Stage.DESIGN_COMPARISON: [Stage.GEOMETRY_DESIGN, Stage.FAILED],
    Stage.GEOMETRY_DESIGN: [Stage.COMPLIANCE, Stage.FAILED],
    Stage.COMPLIANCE: [Stage.TRIAL_PLANNING, Stage.FAILED],
    Stage.TRIAL_PLANNING: [Stage.REPORT, Stage.FAILED],
    Stage.REPORT: [Stage.DONE, Stage.FAILED],
    Stage.DONE: [],  # Terminal
    Stage.FAILED: [],  # Terminal
}


def can_transition(from_stage: Stage, to_stage: Stage) -> bool:
    """Check if a stage transition is valid."""
    return to_stage in STAGE_TRANSITIONS.get(from_stage, [])
