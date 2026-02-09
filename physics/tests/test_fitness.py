"""
Tests for Fitness Function

Sprint 5 Task S5-T2 verification.
"""

import pytest

from app.sumo.optimization.fitness import (
    FitnessFunction,
    FitnessResult,
    FitnessWeights,
    MetricsInput,
    ObjectiveType,
)


class TestFitnessWeights:
    """Tests for FitnessWeights."""

    def test_default_weights(self):
        """Default weights should sum to 1."""
        weights = FitnessWeights()
        total = weights.safety + weights.capacity + weights.delay
        assert total == pytest.approx(1.0)

    def test_safety_priority(self):
        """Safety priority should weight safety highest."""
        weights = FitnessWeights.safety_priority()
        assert weights.safety > weights.capacity
        assert weights.safety > weights.delay

    def test_normalization(self):
        """Weights should be normalized."""
        weights = FitnessWeights(safety=2.0, capacity=1.0, delay=1.0)
        total = weights.safety + weights.capacity + weights.delay
        assert total == pytest.approx(1.0)


class TestMetricsInput:
    """Tests for MetricsInput."""

    def test_default_values(self):
        """Default should have zeros."""
        metrics = MetricsInput()
        assert metrics.conflict_count == 0
        assert metrics.throughput_vph == 0.0


class TestFitnessResult:
    """Tests for FitnessResult."""

    def test_dominates(self):
        """Should detect Pareto domination."""
        better = FitnessResult(
            total_fitness=0.8,
            safety_score=0.5,
            capacity_score=0.4,
            delay_score=0.3,
        )
        worse = FitnessResult(
            total_fitness=0.6,
            safety_score=0.3,
            capacity_score=0.2,
            delay_score=0.2,
        )
        
        assert better.dominates(worse) is True
        assert worse.dominates(better) is False


class TestFitnessFunction:
    """Tests for FitnessFunction."""

    def test_evaluate_good_metrics(self):
        """Good metrics should get high fitness."""
        fn = FitnessFunction()
        
        good_metrics = MetricsInput(
            conflict_count=5,
            near_miss_count=1,
            ped_vehicle_conflicts=0,
            throughput_vph=3000,
            v_c_ratio=0.75,
            queue_spillback_count=0,
            avg_delay_sec=25,
            max_delay_sec=60,
            ped_avg_delay_sec=10,
            ped_los_grade="B",
        )
        
        result = fn.evaluate(good_metrics)
        
        assert result.total_fitness > 0.6
        assert result.safety_score > 0
        assert result.capacity_score > 0

    def test_evaluate_bad_metrics(self):
        """Bad metrics should get low fitness."""
        fn = FitnessFunction()
        
        bad_metrics = MetricsInput(
            conflict_count=40,
            near_miss_count=20,
            ped_vehicle_conflicts=10,
            throughput_vph=500,
            v_c_ratio=1.2,
            queue_spillback_count=5,
            avg_delay_sec=100,
            max_delay_sec=200,
            ped_avg_delay_sec=50,
            ped_los_grade="F",
        )
        
        result = fn.evaluate(bad_metrics)
        
        assert result.total_fitness < 0.4

    def test_safety_weight_effect(self):
        """Higher safety weight should prioritize safety."""
        safety_fn = FitnessFunction(weights=FitnessWeights.safety_priority())
        balanced_fn = FitnessFunction(weights=FitnessWeights.balanced())
        
        metrics = MetricsInput(
            conflict_count=5,
            throughput_vph=2000,
            avg_delay_sec=40,
        )
        
        safety_result = safety_fn.evaluate(metrics)
        balanced_result = balanced_fn.evaluate(metrics)
        
        # Safety-weighted fitness should differ from balanced
        assert safety_result.safety_score >= balanced_result.safety_score

    def test_penalties_applied(self):
        """Penalties should reduce fitness."""
        fn = FitnessFunction()
        
        # With spillback
        with_spillback = MetricsInput(
            conflict_count=5,
            throughput_vph=2000,
            queue_spillback_count=3,
        )
        
        without_spillback = MetricsInput(
            conflict_count=5,
            throughput_vph=2000,
            queue_spillback_count=0,
        )
        
        r1 = fn.evaluate(with_spillback)
        r2 = fn.evaluate(without_spillback)
        
        assert r1.total_fitness < r2.total_fitness
        assert len(r1.penalties) > 0

    def test_compare(self):
        """Should compare fitness results correctly."""
        fn = FitnessFunction()
        
        better = FitnessResult(0.8, 0.3, 0.3, 0.2)
        worse = FitnessResult(0.5, 0.2, 0.2, 0.1)
        
        assert fn.compare(better, worse) == 1
        assert fn.compare(worse, better) == -1
        assert fn.compare(better, better) == 0
