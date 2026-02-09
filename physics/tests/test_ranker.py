"""
Tests for Result Ranker

Sprint 5 Task S5-T5 verification.
"""

import pytest

from app.sumo.optimization.ranker import (
    ResultRanker,
    RankedResult,
    RankingResult,
    RankingMethod,
)
from app.sumo.optimization.genetic import Individual, GAResult
from app.sumo.optimization.parameters import OptimizationParameters
from app.sumo.optimization.fitness import FitnessResult


def create_test_individual(safety: float, capacity: float, delay: float) -> Individual:
    """Create test individual with specified fitness."""
    ind = Individual(parameters=OptimizationParameters.default())
    ind.fitness = FitnessResult(
        total_fitness=safety + capacity + delay,
        safety_score=safety,
        capacity_score=capacity,
        delay_score=delay,
        normalized_safety=safety,
        normalized_capacity=capacity,
        normalized_delay=delay,
    )
    return ind


def create_test_ga_result(individuals: list[Individual]) -> GAResult:
    """Create test GA result."""
    best = individuals[0] if individuals else Individual(OptimizationParameters.default())
    if individuals:
        best = max(individuals, key=lambda x: x.fitness_value)
    return GAResult(
        best_individual=best,
        population=individuals,
        generations_run=10,
        convergence_history=[0.5, 0.6, 0.7],
        avg_fitness_history=[0.4, 0.5, 0.55],
        diversity_history=[0.8, 0.6, 0.4],
    )


class TestRankedResult:
    """Tests for RankedResult."""

    def test_create(self):
        """Should create ranked result."""
        ind = create_test_individual(0.5, 0.3, 0.2)
        ranked = RankedResult(
            rank=1,
            individual=ind,
            total_score=1.0,
            safety_score=0.5,
            capacity_score=0.3,
            delay_score=0.2,
        )
        assert ranked.rank == 1


class TestResultRanker:
    """Tests for ResultRanker."""

    def test_safety_first_ranking(self):
        """Should rank by safety first."""
        ranker = ResultRanker(method=RankingMethod.SAFETY_FIRST)
        
        individuals = [
            create_test_individual(0.3, 0.8, 0.5),  # Low safety, high capacity
            create_test_individual(0.8, 0.3, 0.3),  # High safety, low capacity
            create_test_individual(0.5, 0.5, 0.5),  # Balanced
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        # Highest safety should be ranked first
        assert ranking.ranked_results[0].safety_score == 0.8

    def test_weighted_sum_ranking(self):
        """Should rank by weighted sum."""
        ranker = ResultRanker(method=RankingMethod.WEIGHTED_SUM)
        
        individuals = [
            create_test_individual(0.3, 0.3, 0.3),
            create_test_individual(0.5, 0.5, 0.5),
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        # Higher total should be first
        assert ranking.ranked_results[0].total_score > ranking.ranked_results[1].total_score

    def test_pareto_ranking(self):
        """Should identify Pareto front."""
        ranker = ResultRanker(method=RankingMethod.PARETO)
        
        individuals = [
            create_test_individual(0.8, 0.3, 0.3),  # Pareto-optimal (high safety)
            create_test_individual(0.3, 0.8, 0.3),  # Pareto-optimal (high capacity)
            create_test_individual(0.2, 0.2, 0.2),  # Dominated
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        assert len(ranking.pareto_front) >= 1

    def test_lexicographic_ranking(self):
        """Should rank lexicographically."""
        ranker = ResultRanker(method=RankingMethod.LEXICOGRAPHIC)
        
        individuals = [
            create_test_individual(0.5, 0.8, 0.3),
            create_test_individual(0.5, 0.3, 0.8),  # Same safety, different capacity
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        # With equal safety, higher capacity should be first
        assert ranking.ranked_results[0].capacity_score >= ranking.ranked_results[1].capacity_score

    def test_empty_population(self):
        """Should handle empty population."""
        ranker = ResultRanker()
        
        ga_result = create_test_ga_result([])
        ranking = ranker.rank(ga_result)
        
        assert len(ranking.ranked_results) == 0
        assert ranking.best is None

    def test_best_property(self):
        """Should return best result."""
        ranker = ResultRanker()
        
        individuals = [
            create_test_individual(0.3, 0.3, 0.3),
            create_test_individual(0.8, 0.5, 0.5),
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        assert ranking.best is not None
        assert ranking.best.rank == 1

    def test_safety_threshold_filter(self):
        """Should filter unsafe configurations."""
        ranker = ResultRanker(method=RankingMethod.SAFETY_FIRST)
        ranker.SAFETY_THRESHOLD = 0.4
        
        individuals = [
            create_test_individual(0.2, 0.8, 0.8),  # Below threshold
            create_test_individual(0.5, 0.5, 0.5),  # Above threshold
        ]
        
        ga_result = create_test_ga_result(individuals)
        ranking = ranker.rank(ga_result)
        
        # Safe one should be first
        assert ranking.ranked_results[0].safety_score >= 0.4
