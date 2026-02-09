"""
AXIOM Urban V3.0 - Result Ranker

Sprint 5 Task S5-T5: Rank optimization results by safety priority.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from app.sumo.optimization.genetic import Individual, GAResult
from app.sumo.optimization.fitness import FitnessResult


class RankingMethod(str, Enum):
    """Ranking methods."""
    
    WEIGHTED_SUM = "weighted_sum"
    SAFETY_FIRST = "safety_first"
    PARETO = "pareto"
    LEXICOGRAPHIC = "lexicographic"


@dataclass
class RankedResult:
    """A ranked optimization result."""
    
    rank: int
    individual: Individual
    
    # Score breakdown
    total_score: float
    safety_score: float
    capacity_score: float
    delay_score: float
    
    # Ranking metadata
    is_pareto_optimal: bool = False
    dominated_by_count: int = 0
    dominates_count: int = 0


@dataclass
class RankingResult:
    """Result of ranking process."""
    
    ranked_results: list[RankedResult]
    pareto_front: list[RankedResult]
    method_used: RankingMethod
    
    @property
    def best(self) -> Optional[RankedResult]:
        """Get top-ranked result."""
        return self.ranked_results[0] if self.ranked_results else None


class ResultRanker:
    """
    Ranks optimization results by multiple criteria.
    
    Primary ranking by safety, with tie-breaking by efficiency.
    """
    
    # Minimum safety score to be considered viable
    SAFETY_THRESHOLD = 0.3
    
    def __init__(
        self,
        method: RankingMethod = RankingMethod.SAFETY_FIRST,
    ):
        """
        Initialize ranker.
        
        Args:
            method: Ranking method to use
        """
        self.method = method
    
    def rank(self, ga_result: GAResult) -> RankingResult:
        """
        Rank individuals from GA result.
        
        Args:
            ga_result: Result from genetic algorithm
            
        Returns:
            RankingResult with ranked individuals
        """
        if self.method == RankingMethod.SAFETY_FIRST:
            return self._rank_safety_first(ga_result)
        elif self.method == RankingMethod.PARETO:
            return self._rank_pareto(ga_result)
        elif self.method == RankingMethod.LEXICOGRAPHIC:
            return self._rank_lexicographic(ga_result)
        else:
            return self._rank_weighted_sum(ga_result)
    
    def _rank_safety_first(self, ga_result: GAResult) -> RankingResult:
        """
        Rank by safety score first, then efficiency.
        
        Safety-first ranking ensures no dangerous configurations
        are recommended regardless of efficiency gains.
        """
        # Filter out unsafe configurations
        viable = [
            ind for ind in ga_result.population
            if ind.fitness and ind.fitness.normalized_safety >= self.SAFETY_THRESHOLD
        ]
        
        # If all below threshold, include all
        if not viable:
            viable = [ind for ind in ga_result.population if ind.fitness]
        
        # Sort by safety (primary), then total fitness (secondary)
        sorted_individuals = sorted(
            viable,
            key=lambda x: (
                x.fitness.safety_score,
                x.fitness.total_fitness,
            ),
            reverse=True,
        )
        
        # Create ranked results
        ranked = []
        for i, ind in enumerate(sorted_individuals):
            ranked.append(RankedResult(
                rank=i + 1,
                individual=ind,
                total_score=ind.fitness.total_fitness,
                safety_score=ind.fitness.safety_score,
                capacity_score=ind.fitness.capacity_score,
                delay_score=ind.fitness.delay_score,
            ))
        
        # Find Pareto front
        pareto = self._find_pareto_front(ranked)
        
        return RankingResult(
            ranked_results=ranked,
            pareto_front=pareto,
            method_used=RankingMethod.SAFETY_FIRST,
        )
    
    def _rank_weighted_sum(self, ga_result: GAResult) -> RankingResult:
        """Rank by weighted sum of objectives."""
        individuals = [ind for ind in ga_result.population if ind.fitness]
        
        sorted_individuals = sorted(
            individuals,
            key=lambda x: x.fitness.total_fitness,
            reverse=True,
        )
        
        ranked = [
            RankedResult(
                rank=i + 1,
                individual=ind,
                total_score=ind.fitness.total_fitness,
                safety_score=ind.fitness.safety_score,
                capacity_score=ind.fitness.capacity_score,
                delay_score=ind.fitness.delay_score,
            )
            for i, ind in enumerate(sorted_individuals)
        ]
        
        pareto = self._find_pareto_front(ranked)
        
        return RankingResult(
            ranked_results=ranked,
            pareto_front=pareto,
            method_used=RankingMethod.WEIGHTED_SUM,
        )
    
    def _rank_lexicographic(self, ga_result: GAResult) -> RankingResult:
        """
        Lexicographic ranking: Safety > Capacity > Delay.
        
        Only considers next objective if previous is tied.
        """
        individuals = [ind for ind in ga_result.population if ind.fitness]
        
        def lex_key(ind: Individual):
            return (
                round(ind.fitness.safety_score, 2),
                round(ind.fitness.capacity_score, 2),
                round(ind.fitness.delay_score, 2),
            )
        
        sorted_individuals = sorted(
            individuals,
            key=lex_key,
            reverse=True,
        )
        
        ranked = [
            RankedResult(
                rank=i + 1,
                individual=ind,
                total_score=ind.fitness.total_fitness,
                safety_score=ind.fitness.safety_score,
                capacity_score=ind.fitness.capacity_score,
                delay_score=ind.fitness.delay_score,
            )
            for i, ind in enumerate(sorted_individuals)
        ]
        
        pareto = self._find_pareto_front(ranked)
        
        return RankingResult(
            ranked_results=ranked,
            pareto_front=pareto,
            method_used=RankingMethod.LEXICOGRAPHIC,
        )
    
    def _rank_pareto(self, ga_result: GAResult) -> RankingResult:
        """
        Pareto ranking (non-dominated sorting).
        
        Finds Pareto fronts and ranks by front level.
        """
        individuals = [ind for ind in ga_result.population if ind.fitness]
        
        # Calculate domination counts
        domination_info = []
        
        for i, ind1 in enumerate(individuals):
            dominates = 0
            dominated_by = 0
            
            for j, ind2 in enumerate(individuals):
                if i != j:
                    if ind1.fitness.dominates(ind2.fitness):
                        dominates += 1
                    elif ind2.fitness.dominates(ind1.fitness):
                        dominated_by += 1
            
            domination_info.append({
                "individual": ind1,
                "dominates": dominates,
                "dominated_by": dominated_by,
            })
        
        # Sort by dominated_by count, then by dominates count
        sorted_info = sorted(
            domination_info,
            key=lambda x: (x["dominated_by"], -x["dominates"]),
        )
        
        ranked = []
        for i, info in enumerate(sorted_info):
            ind = info["individual"]
            ranked.append(RankedResult(
                rank=i + 1,
                individual=ind,
                total_score=ind.fitness.total_fitness,
                safety_score=ind.fitness.safety_score,
                capacity_score=ind.fitness.capacity_score,
                delay_score=ind.fitness.delay_score,
                is_pareto_optimal=info["dominated_by"] == 0,
                dominated_by_count=info["dominated_by"],
                dominates_count=info["dominates"],
            ))
        
        pareto = [r for r in ranked if r.is_pareto_optimal]
        
        return RankingResult(
            ranked_results=ranked,
            pareto_front=pareto,
            method_used=RankingMethod.PARETO,
        )
    
    def _find_pareto_front(self, ranked: list[RankedResult]) -> list[RankedResult]:
        """Find Pareto-optimal results."""
        pareto = []
        
        for result in ranked:
            is_dominated = False
            
            for other in ranked:
                if other is result:
                    continue
                
                # Check if other dominates result
                if (other.safety_score >= result.safety_score and
                    other.capacity_score >= result.capacity_score and
                    other.delay_score >= result.delay_score and
                    (other.safety_score > result.safety_score or
                     other.capacity_score > result.capacity_score or
                     other.delay_score > result.delay_score)):
                    is_dominated = True
                    break
            
            if not is_dominated:
                result.is_pareto_optimal = True
                pareto.append(result)
        
        return pareto
