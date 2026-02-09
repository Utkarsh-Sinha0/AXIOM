"""
AXIOM Urban - Pareto Front Ranker

Identifies Pareto-optimal design alternatives from a set of
multi-objective scores (safety, throughput, cost, compliance).
"""

from typing import Sequence


class ParetoRanker:
    """
    Identifies Pareto-optimal solutions from a set of score tuples.

    A solution is Pareto-optimal if no other solution is strictly better
    on ALL objectives simultaneously.

    Usage::

        ranker = ParetoRanker()
        flags = ranker.pareto_flags([
            (80, 70, 60, 90),  # design A scores
            (75, 85, 55, 88),  # design B scores
            (60, 60, 90, 70),  # design C scores
        ])
        # flags = [True, True, False]  (A and B are Pareto-optimal)
    """

    def pareto_flags(
        self,
        scores: Sequence[tuple[float, ...]],
    ) -> list[bool]:
        """
        Compute Pareto-optimality flags for a list of score tuples.

        All objectives are treated as *maximisation* targets.  A solution
        *dominates* another if it is >= on every objective and strictly >
        on at least one.

        Args:
            scores: List of score tuples (one per design alternative).
                    Each tuple has the same length (one value per objective).

        Returns:
            Boolean list of the same length; ``True`` marks a Pareto-optimal
            solution.
        """
        if not scores:
            return []

        n = len(scores)
        is_pareto = [True] * n

        for i in range(n):
            if not is_pareto[i]:
                continue
            for j in range(n):
                if i == j or not is_pareto[j]:
                    continue
                # Check if j dominates i
                if self._dominates(scores[j], scores[i]):
                    is_pareto[i] = False
                    break

        return is_pareto

    @staticmethod
    def _dominates(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
        """Return True if *a* dominates *b* (all >=, at least one >)."""
        at_least_one_better = False
        for va, vb in zip(a, b):
            if va < vb:
                return False
            if va > vb:
                at_least_one_better = True
        return at_least_one_better
