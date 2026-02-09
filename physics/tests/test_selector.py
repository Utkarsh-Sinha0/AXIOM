"""
Tests for Recommendation Selector

Sprint 5 Task S5-T6 verification.
"""

import pytest

from app.sumo.optimization.selector import (
    RecommendationSelector,
    Recommendation,
    SelectionResult,
    MetricComparison,
)
from app.sumo.optimization.ranker import RankedResult, RankingResult, RankingMethod
from app.sumo.optimization.genetic import Individual
from app.sumo.optimization.parameters import OptimizationParameters
from app.sumo.optimization.fitness import FitnessResult


def create_ranked(rank: int, safety: float, capacity: float, delay: float) -> RankedResult:
    """Create test ranked result."""
    params = OptimizationParameters.random()
    ind = Individual(parameters=params)
    ind.fitness = FitnessResult(
        total_fitness=safety + capacity + delay,
        safety_score=safety,
        capacity_score=capacity,
        delay_score=delay,
    )
    
    return RankedResult(
        rank=rank,
        individual=ind,
        total_score=safety + capacity + delay,
        safety_score=safety,
        capacity_score=capacity,
        delay_score=delay,
    )


class TestRecommendationSelector:
    """Tests for RecommendationSelector."""

    def test_select_top_3(self):
        """Should select top 3 recommendations."""
        selector = RecommendationSelector()
        
        ranked = [
            create_ranked(1, 0.8, 0.5, 0.5),
            create_ranked(2, 0.7, 0.6, 0.5),
            create_ranked(3, 0.6, 0.7, 0.6),
            create_ranked(4, 0.5, 0.5, 0.5),
        ]
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=ranked[:2],
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=3)
        
        assert len(result.recommendations) == 3
        assert result.total_candidates_considered == 4

    def test_diversity_selection(self):
        """Should select diverse recommendations."""
        selector = RecommendationSelector(diversity_threshold=0.05)
        
        # Create similar configurations
        ranked = [create_ranked(i, 0.7, 0.5, 0.5) for i in range(1, 6)]
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=[],
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=3)
        
        # Should still get 3 even if not diverse
        assert len(result.recommendations) == 3

    def test_recommendation_format(self):
        """Should format recommendations correctly."""
        selector = RecommendationSelector()
        
        ranked = [create_ranked(1, 0.8, 0.5, 0.5)]
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=ranked,
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=1)
        
        rec = result.recommendations[0]
        
        assert rec.rank == 1
        assert rec.title is not None
        assert rec.summary is not None
        assert rec.parameters is not None
        assert len(rec.justification_points) > 0

    def test_with_baseline_comparison(self):
        """Should generate metric comparisons with baseline."""
        selector = RecommendationSelector()
        
        baseline = OptimizationParameters(cycle_time_sec=60)
        
        ranked = [create_ranked(1, 0.8, 0.5, 0.5)]
        ranked[0].individual.parameters.cycle_time_sec = 90
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=ranked,
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=1, baseline=baseline)
        
        assert result.baseline_parameters == baseline
        
        rec = result.recommendations[0]
        assert len(rec.metric_comparisons) > 0

    def test_empty_ranking(self):
        """Should handle empty ranking."""
        selector = RecommendationSelector()
        
        ranking_result = RankingResult(
            ranked_results=[],
            pareto_front=[],
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=3)
        
        assert len(result.recommendations) == 0
        assert result.total_candidates_considered == 0

    def test_implementation_notes(self):
        """Should generate implementation notes."""
        selector = RecommendationSelector()
        
        ranked = [create_ranked(1, 0.8, 0.5, 0.5)]
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=ranked,
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=1)
        
        rec = result.recommendations[0]
        assert len(rec.implementation_notes) > 0
        assert any("cycle" in note.lower() for note in rec.implementation_notes)

    def test_trade_offs_identified(self):
        """Should identify trade-offs."""
        selector = RecommendationSelector()
        
        # High safety but low capacity
        ranked = [create_ranked(1, 0.9, 0.3, 0.5)]
        
        ranking_result = RankingResult(
            ranked_results=ranked,
            pareto_front=ranked,
            method_used=RankingMethod.SAFETY_FIRST,
        )
        
        result = selector.select_top(ranking_result, n=1)
        
        rec = result.recommendations[0]
        # Should note safety priority trade-off
        assert len(rec.trade_offs) > 0


class TestMetricComparison:
    """Tests for MetricComparison."""

    def test_create(self):
        """Should create metric comparison."""
        comp = MetricComparison(
            metric_name="Cycle Time",
            before_value=60,
            after_value=90,
            unit="seconds",
            improvement_pct=50.0,
            is_improved=True,
        )
        
        assert comp.improvement_pct == 50.0
        assert comp.is_improved is True
