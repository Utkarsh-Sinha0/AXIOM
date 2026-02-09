"""
AXIOM Urban V3.0 - Fitness Function

Sprint 5 Task S5-T2: Multi-objective fitness for GA optimization.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class ObjectiveType(str, Enum):
    """Optimization objectives."""
    
    SAFETY = "safety"
    CAPACITY = "capacity"
    DELAY = "delay"
    EMISSIONS = "emissions"
    PEDESTRIAN = "pedestrian"


@dataclass
class MetricsInput:
    """Input metrics from SUMO simulation."""
    
    # Safety metrics
    conflict_count: int = 0
    near_miss_count: int = 0
    ped_vehicle_conflicts: int = 0
    
    # Capacity metrics
    throughput_vph: float = 0.0
    v_c_ratio: float = 0.0
    queue_spillback_count: int = 0
    
    # Delay metrics
    avg_delay_sec: float = 0.0
    max_delay_sec: float = 0.0
    total_delay_veh_hours: float = 0.0
    
    # Pedestrian metrics
    ped_avg_delay_sec: float = 0.0
    ped_los_grade: str = "C"
    
    # Emissions (optional)
    total_co2_kg: float = 0.0
    total_nox_g: float = 0.0


@dataclass
class FitnessResult:
    """Result of fitness evaluation."""
    
    total_fitness: float
    safety_score: float
    capacity_score: float
    delay_score: float
    
    # Component breakdowns
    component_scores: dict[str, float] = None
    penalties: list[str] = None
    
    # Normalized scores (0-1, higher is better)
    normalized_safety: float = 0.0
    normalized_capacity: float = 0.0
    normalized_delay: float = 0.0
    
    def __post_init__(self):
        if self.component_scores is None:
            self.component_scores = {}
        if self.penalties is None:
            self.penalties = []
    
    def dominates(self, other: "FitnessResult") -> bool:
        """Check if this result Pareto-dominates another."""
        better_in_any = False
        
        if self.safety_score > other.safety_score:
            better_in_any = True
        elif self.safety_score < other.safety_score:
            return False
        
        if self.capacity_score > other.capacity_score:
            better_in_any = True
        elif self.capacity_score < other.capacity_score:
            return False
        
        if self.delay_score > other.delay_score:
            better_in_any = True
        elif self.delay_score < other.delay_score:
            return False
        
        return better_in_any


@dataclass
class FitnessWeights:
    """Weights for multi-objective optimization."""
    
    safety: float = 0.4
    capacity: float = 0.3
    delay: float = 0.3
    
    def __post_init__(self):
        total = self.safety + self.capacity + self.delay
        if abs(total - 1.0) > 0.01:
            # Normalize weights
            self.safety /= total
            self.capacity /= total
            self.delay /= total
    
    @classmethod
    def safety_priority(cls) -> "FitnessWeights":
        """Safety-first weighting."""
        return cls(safety=0.6, capacity=0.2, delay=0.2)
    
    @classmethod
    def balanced(cls) -> "FitnessWeights":
        """Balanced weighting."""
        return cls(safety=0.33, capacity=0.33, delay=0.34)
    
    @classmethod
    def capacity_priority(cls) -> "FitnessWeights":
        """Capacity-first weighting."""
        return cls(safety=0.25, capacity=0.5, delay=0.25)


class FitnessFunction:
    """
    Multi-objective fitness function for junction optimization.
    
    Combines safety, capacity, and delay into a single score.
    """
    
    # Reference values for normalization
    MAX_CONFLICTS = 50
    MAX_THROUGHPUT = 4000  # vph
    MAX_DELAY = 120  # seconds
    MAX_PED_DELAY = 60  # seconds
    
    def __init__(
        self,
        weights: Optional[FitnessWeights] = None,
    ):
        """
        Initialize fitness function.
        
        Args:
            weights: Objective weights (default: safety priority)
        """
        self.weights = weights or FitnessWeights()
    
    def evaluate(self, metrics: MetricsInput) -> FitnessResult:
        """
        Evaluate fitness from simulation metrics.
        
        Args:
            metrics: Metrics from SUMO simulation
            
        Returns:
            FitnessResult with scores and breakdown
        """
        # Calculate component scores (higher is better, 0-1 range)
        safety_score = self._calculate_safety_score(metrics)
        capacity_score = self._calculate_capacity_score(metrics)
        delay_score = self._calculate_delay_score(metrics)
        
        # Apply penalties
        penalties = []
        penalty_factor = 1.0
        
        # Penalty for queue spillback
        if metrics.queue_spillback_count > 0:
            penalty_factor *= 0.9
            penalties.append(f"Queue spillback ({metrics.queue_spillback_count}x)")
        
        # Penalty for pedestrian conflicts
        if metrics.ped_vehicle_conflicts > 5:
            penalty_factor *= 0.85
            penalties.append(f"Ped conflicts ({metrics.ped_vehicle_conflicts})")
        
        # Penalty for very high delays
        if metrics.avg_delay_sec > 80:
            penalty_factor *= 0.8
            penalties.append(f"High delay ({metrics.avg_delay_sec:.0f}s)")
        
        # Weighted combination
        total_fitness = (
            self.weights.safety * safety_score +
            self.weights.capacity * capacity_score +
            self.weights.delay * delay_score
        ) * penalty_factor
        
        return FitnessResult(
            total_fitness=total_fitness,
            safety_score=safety_score * self.weights.safety,
            capacity_score=capacity_score * self.weights.capacity,
            delay_score=delay_score * self.weights.delay,
            component_scores={
                "safety_raw": safety_score,
                "capacity_raw": capacity_score,
                "delay_raw": delay_score,
                "penalty_factor": penalty_factor,
            },
            penalties=penalties,
            normalized_safety=safety_score,
            normalized_capacity=capacity_score,
            normalized_delay=delay_score,
        )
    
    def _calculate_safety_score(self, metrics: MetricsInput) -> float:
        """
        Calculate safety score (0-1, higher is safer).
        
        Based on conflict counts and pedestrian safety.
        """
        # Total conflicts (vehicle + ped)
        total_conflicts = (
            metrics.conflict_count +
            metrics.near_miss_count * 0.5 +
            metrics.ped_vehicle_conflicts * 2  # Weight ped conflicts higher
        )
        
        # Normalize (fewer conflicts = higher score)
        conflict_score = max(0, 1 - (total_conflicts / self.MAX_CONFLICTS))
        
        # Pedestrian LOS component
        ped_los_scores = {"A": 1.0, "B": 0.85, "C": 0.7, "D": 0.5, "E": 0.3, "F": 0.1}
        ped_score = ped_los_scores.get(metrics.ped_los_grade, 0.5)
        
        # Combine (weighted average)
        return 0.7 * conflict_score + 0.3 * ped_score
    
    def _calculate_capacity_score(self, metrics: MetricsInput) -> float:
        """
        Calculate capacity score (0-1, higher is better).
        
        Based on throughput and v/c ratio.
        """
        # Throughput score (higher = better)
        throughput_score = min(1.0, metrics.throughput_vph / self.MAX_THROUGHPUT)
        
        # V/C score (lower = better, but not too low)
        # Optimal v/c is around 0.7-0.85
        if metrics.v_c_ratio <= 0.85:
            vc_score = 1.0
        elif metrics.v_c_ratio <= 1.0:
            vc_score = 1.0 - (metrics.v_c_ratio - 0.85) * 3  # Steep penalty
        else:
            vc_score = max(0, 0.5 - (metrics.v_c_ratio - 1.0))  # Oversaturated
        
        # Spillback penalty
        spillback_penalty = max(0, 1 - metrics.queue_spillback_count * 0.1)
        
        return 0.4 * throughput_score + 0.4 * vc_score + 0.2 * spillback_penalty
    
    def _calculate_delay_score(self, metrics: MetricsInput) -> float:
        """
        Calculate delay score (0-1, lower delay = higher score).
        
        Based on average and max delays.
        """
        # Average delay score
        avg_delay_score = max(0, 1 - (metrics.avg_delay_sec / self.MAX_DELAY))
        
        # Max delay score (penalize very long waits)
        max_delay_score = max(0, 1 - (metrics.max_delay_sec / (self.MAX_DELAY * 2)))
        
        # Pedestrian delay score
        ped_delay_score = max(0, 1 - (metrics.ped_avg_delay_sec / self.MAX_PED_DELAY))
        
        return 0.5 * avg_delay_score + 0.3 * max_delay_score + 0.2 * ped_delay_score
    
    def compare(
        self,
        result1: FitnessResult,
        result2: FitnessResult,
    ) -> int:
        """
        Compare two fitness results.
        
        Returns:
            1 if result1 is better, -1 if result2 is better, 0 if equal
        """
        if result1.total_fitness > result2.total_fitness:
            return 1
        elif result1.total_fitness < result2.total_fitness:
            return -1
        
        # Tie-break by safety
        if result1.safety_score > result2.safety_score:
            return 1
        elif result1.safety_score < result2.safety_score:
            return -1
        
        return 0
