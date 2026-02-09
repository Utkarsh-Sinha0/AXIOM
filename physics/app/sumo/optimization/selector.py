"""
AXIOM Urban V3.0 - Recommendation Selector

Sprint 5 Task S5-T6: Select and format top 3 recommendations.
"""

from dataclasses import dataclass, field
from typing import Optional

from app.sumo.optimization.parameters import OptimizationParameters
from app.sumo.optimization.ranker import RankedResult, RankingResult


@dataclass
class MetricComparison:
    """Before/after comparison for one metric."""
    
    metric_name: str
    before_value: float
    after_value: float
    unit: str
    improvement_pct: float
    is_improved: bool


@dataclass
class Recommendation:
    """A formatted recommendation for the user."""
    
    rank: int
    title: str
    summary: str
    
    # Configuration
    parameters: OptimizationParameters
    
    # Scores
    safety_score: float
    capacity_score: float
    delay_score: float
    overall_score: float
    
    # Justification
    justification_points: list[str] = field(default_factory=list)
    
    # Trade-offs
    trade_offs: list[str] = field(default_factory=list)
    
    # Before/after comparison
    metric_comparisons: list[MetricComparison] = field(default_factory=list)
    
    # Implementation notes
    implementation_notes: list[str] = field(default_factory=list)


@dataclass
class SelectionResult:
    """Result of recommendation selection."""
    
    recommendations: list[Recommendation]
    baseline_parameters: Optional[OptimizationParameters] = None
    total_candidates_considered: int = 0


class RecommendationSelector:
    """
    Selects and formats top N recommendations from ranked results.
    
    Ensures diversity in recommendations and provides clear justifications.
    """
    
    def __init__(
        self,
        diversity_threshold: float = 0.1,
    ):
        """
        Initialize selector.
        
        Args:
            diversity_threshold: Minimum difference between recommendations
        """
        self.diversity_threshold = diversity_threshold
    
    def select_top(
        self,
        ranking_result: RankingResult,
        n: int = 3,
        baseline: Optional[OptimizationParameters] = None,
    ) -> SelectionResult:
        """
        Select top N diverse recommendations.
        
        Args:
            ranking_result: Ranked results from optimizer
            n: Number of recommendations to select
            baseline: Baseline parameters for comparison
            
        Returns:
            SelectionResult with formatted recommendations
        """
        if not ranking_result.ranked_results:
            return SelectionResult(
                recommendations=[],
                baseline_parameters=baseline,
                total_candidates_considered=0,
            )
        
        # Select diverse top recommendations
        selected = self._select_diverse(ranking_result.ranked_results, n)
        
        # Format as recommendations
        recommendations = []
        for i, ranked in enumerate(selected):
            rec = self._format_recommendation(
                ranked,
                rank=i + 1,
                baseline=baseline,
            )
            recommendations.append(rec)
        
        return SelectionResult(
            recommendations=recommendations,
            baseline_parameters=baseline,
            total_candidates_considered=len(ranking_result.ranked_results),
        )
    
    def _select_diverse(
        self,
        ranked: list[RankedResult],
        n: int,
    ) -> list[RankedResult]:
        """Select diverse top N results."""
        if len(ranked) <= n:
            return ranked
        
        selected = [ranked[0]]  # Always include top
        
        for candidate in ranked[1:]:
            if len(selected) >= n:
                break
            
            # Check diversity from already selected
            is_diverse = True
            for sel in selected:
                distance = self._calculate_distance(
                    candidate.individual.parameters,
                    sel.individual.parameters,
                )
                if distance < self.diversity_threshold:
                    is_diverse = False
                    break
            
            if is_diverse:
                selected.append(candidate)
        
        # If not enough diverse, fill with top remaining
        if len(selected) < n:
            for candidate in ranked:
                if candidate not in selected:
                    selected.append(candidate)
                    if len(selected) >= n:
                        break
        
        return selected
    
    def _calculate_distance(
        self,
        params1: OptimizationParameters,
        params2: OptimizationParameters,
    ) -> float:
        """Calculate normalized distance between two configurations."""
        vec1 = params1.encode()
        vec2 = params2.encode()
        
        total_diff = sum((a - b) ** 2 for a, b in zip(vec1, vec2)) ** 0.5
        max_dist = len(vec1) ** 0.5
        
        return total_diff / max_dist if max_dist > 0 else 0
    
    def _format_recommendation(
        self,
        ranked: RankedResult,
        rank: int,
        baseline: Optional[OptimizationParameters],
    ) -> Recommendation:
        """Format a ranked result as a recommendation."""
        params = ranked.individual.parameters
        
        # Generate title
        title = self._generate_title(params, rank)
        
        # Generate summary
        summary = self._generate_summary(params, ranked)
        
        # Generate justification
        justification = self._generate_justification(ranked)
        
        # Identify trade-offs
        trade_offs = self._identify_trade_offs(ranked)
        
        # Generate metric comparisons
        comparisons = []
        if baseline:
            comparisons = self._generate_comparisons(baseline, params)
        
        # Implementation notes
        notes = self._generate_implementation_notes(params)
        
        return Recommendation(
            rank=rank,
            title=title,
            summary=summary,
            parameters=params,
            safety_score=ranked.safety_score,
            capacity_score=ranked.capacity_score,
            delay_score=ranked.delay_score,
            overall_score=ranked.total_score,
            justification_points=justification,
            trade_offs=trade_offs,
            metric_comparisons=comparisons,
            implementation_notes=notes,
        )
    
    def _generate_title(
        self,
        params: OptimizationParameters,
        rank: int,
    ) -> str:
        """Generate descriptive title."""
        cycle = params.cycle_time_sec
        lanes = sum(a.num_lanes for a in params.approaches)
        
        if rank == 1:
            prefix = "Recommended"
        elif rank == 2:
            prefix = "Alternative A"
        else:
            prefix = "Alternative B"
        
        return f"{prefix}: {cycle}s Cycle, {lanes}-Lane Configuration"
    
    def _generate_summary(
        self,
        params: OptimizationParameters,
        ranked: RankedResult,
    ) -> str:
        """Generate one-line summary."""
        main_phase = max(params.phases, key=lambda p: p.green_split)
        
        return (
            f"{params.cycle_time_sec}s cycle with {main_phase.green_split:.0%} "
            f"primary green. Safety: {ranked.safety_score:.2f}, "
            f"Capacity: {ranked.capacity_score:.2f}"
        )
    
    def _generate_justification(self, ranked: RankedResult) -> list[str]:
        """Generate justification points."""
        points = []
        
        if ranked.safety_score > 0.3:
            points.append(f"Safety score {ranked.safety_score:.2f} exceeds minimum threshold")
        
        if ranked.capacity_score > 0.4:
            points.append(f"Provides adequate capacity utilization ({ranked.capacity_score:.2f})")
        
        if ranked.delay_score > 0.5:
            points.append(f"Maintains acceptable delay levels ({ranked.delay_score:.2f})")
        
        if ranked.is_pareto_optimal:
            points.append("Pareto-optimal: no configuration dominates across all metrics")
        
        params = ranked.individual.parameters
        if params.ped_green_sec >= 15:
            points.append(f"Adequate pedestrian crossing time ({params.ped_green_sec}s)")
        
        return points
    
    def _identify_trade_offs(self, ranked: RankedResult) -> list[str]:
        """Identify trade-offs in the configuration."""
        trade_offs = []
        
        if ranked.safety_score > ranked.capacity_score:
            trade_offs.append("Prioritizes safety over maximum throughput")
        
        if ranked.delay_score < 0.4:
            trade_offs.append("May result in moderate delays during peak hours")
        
        params = ranked.individual.parameters
        if params.cycle_time_sec > 120:
            trade_offs.append("Longer cycle time increases pedestrian waiting")
        
        if any(a.left_turn_lane for a in params.approaches):
            trade_offs.append("Dedicated turn lanes require additional right-of-way")
        
        return trade_offs
    
    def _generate_comparisons(
        self,
        baseline: OptimizationParameters,
        optimized: OptimizationParameters,
    ) -> list[MetricComparison]:
        """Generate before/after metric comparisons."""
        comparisons = []
        
        # Cycle time
        if baseline.cycle_time_sec != optimized.cycle_time_sec:
            pct = ((optimized.cycle_time_sec - baseline.cycle_time_sec) / 
                   baseline.cycle_time_sec) * 100
            comparisons.append(MetricComparison(
                metric_name="Cycle Time",
                before_value=baseline.cycle_time_sec,
                after_value=optimized.cycle_time_sec,
                unit="seconds",
                improvement_pct=pct,
                is_improved=abs(optimized.cycle_time_sec - 90) < abs(baseline.cycle_time_sec - 90),
            ))
        
        # Total lanes
        base_lanes = sum(a.num_lanes for a in baseline.approaches)
        opt_lanes = sum(a.num_lanes for a in optimized.approaches)
        if base_lanes != opt_lanes:
            pct = ((opt_lanes - base_lanes) / base_lanes) * 100
            comparisons.append(MetricComparison(
                metric_name="Total Lanes",
                before_value=base_lanes,
                after_value=opt_lanes,
                unit="lanes",
                improvement_pct=pct,
                is_improved=opt_lanes > base_lanes,
            ))
        
        return comparisons
    
    def _generate_implementation_notes(
        self,
        params: OptimizationParameters,
    ) -> list[str]:
        """Generate implementation notes."""
        notes = []
        
        notes.append(f"Program signal controller with {params.cycle_time_sec}s cycle")
        
        for phase in params.phases:
            green = phase.get_green_time(params.cycle_time_sec)
            notes.append(f"Phase {phase.phase_id}: {green:.0f}s green, {phase.yellow_sec}s yellow")
        
        for approach in params.approaches:
            lane_desc = []
            if approach.left_turn_lane:
                lane_desc.append("1 left-turn")
            lane_desc.append(f"{approach.through_lanes} through")
            if approach.right_turn_lane:
                lane_desc.append("1 right-turn")
            
            notes.append(f"Approach {approach.approach_id}: {', '.join(lane_desc)}")
        
        return notes
