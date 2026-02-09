"""
AXIOM Urban V2.0 - Baseline Service

Computes the do-nothing baseline scenario for a corridor by running
physics models on the existing geometry.  Every subsequent design
alternative is measured as Δ from this baseline.
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models.corridors import (
    Corridor,
    CorridorJunction,
    CorridorLink,
)
from app.infrastructure.database.models.design_alternatives import BaselineScenario
from app.infrastructure.database.models.physics import PhysicsResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# LOS thresholds (HCM 6th edition delay-based for signalized intersections)
# ---------------------------------------------------------------------------
_LOS_THRESHOLDS: list[tuple[float, str]] = [
    (10.0, "A"),
    (20.0, "B"),
    (35.0, "C"),
    (55.0, "D"),
    (80.0, "E"),
]


def _delay_to_los(avg_delay_sec: float) -> str:
    """Map average control delay to LOS letter grade."""
    for threshold, grade in _LOS_THRESHOLDS:
        if avg_delay_sec <= threshold:
            return grade
    return "F"


def _pedestrian_delay_to_los(avg_delay_sec: float) -> str:
    """Map average pedestrian delay to LOS letter grade (HCM Exhibit 18-4)."""
    if avg_delay_sec <= 10:
        return "A"
    if avg_delay_sec <= 20:
        return "B"
    if avg_delay_sec <= 30:
        return "C"
    if avg_delay_sec <= 40:
        return "D"
    if avg_delay_sec <= 60:
        return "E"
    return "F"


def _estimate_conflict_points(junction: CorridorJunction) -> int:
    """
    Estimate crossing conflict points for a junction based on its type
    and number of approaches.  Uses standard traffic engineering formulas:
      4-way signalised  → 32 conflict points
      4-way unsignalised → 32
      T-junction         → 9
      roundabout         → 8  (single-lane)
    """
    jtype = (junction.junction_type or "").lower()
    if "roundabout" in jtype:
        return 8
    if jtype in ("t", "y", "3-way"):
        return 9
    # Default to 4-arm
    return 32


class BaselineService:
    """
    Computes and persists the do-nothing baseline scenario for a job.

    The baseline is derived from:
    - LWR results already computed for each link (via physics_baseline stage)
    - Junction topology for conflict-point counts
    - Simple capacity/demand ratios for throughput
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def compute_baseline(self, job_id: uuid.UUID) -> dict[str, Any]:
        """
        Compute baseline metrics and persist to ``BaselineScenario``.

        Returns:
            Dict of baseline metrics suitable for tool result output.
        """
        # 1. Load corridor -----------------------------------------------
        corridor = await self._load_corridor(job_id)
        if corridor is None:
            return {"success": False, "error": "No corridor found for job"}

        links = await self._load_links(corridor.id)
        junctions = await self._load_junctions(corridor.id)
        physics = await self._load_physics(job_id)

        # 2. Compute aggregate metrics -----------------------------------
        avg_delay = self._compute_avg_delay(links, physics)
        avg_queue = self._compute_avg_queue(physics)
        throughput = self._compute_throughput(links)
        conflict_pts = sum(_estimate_conflict_points(j) for j in junctions)
        safety = self._compute_safety_score(conflict_pts, avg_delay, physics)
        los = _delay_to_los(avg_delay) if avg_delay is not None else None
        ped_los = _pedestrian_delay_to_los(avg_delay * 1.3) if avg_delay else None

        physics_snapshot = self._build_physics_snapshot(links, physics, junctions)

        # 3. Persist ------------------------------------------------------
        baseline = BaselineScenario(
            job_id=job_id,
            avg_los=los,
            avg_delay_sec=avg_delay,
            avg_queue_length_m=avg_queue,
            throughput_vph=throughput,
            safety_score=safety,
            pedestrian_los=ped_los,
            conflict_points=conflict_pts,
            physics_snapshot=physics_snapshot,
            computed_at=datetime.now(timezone.utc),
        )

        # Upsert: replace existing baseline if re-computed
        existing = await self.session.execute(
            select(BaselineScenario).where(BaselineScenario.job_id == job_id)
        )
        old = existing.scalar_one_or_none()
        if old:
            await self.session.delete(old)
            await self.session.flush()

        self.session.add(baseline)
        await self.session.commit()

        logger.info(
            "Baseline computed for job %s: LOS=%s delay=%.1fs queue=%.1fm throughput=%d safety=%.1f",
            job_id, los, avg_delay or 0, avg_queue or 0, throughput or 0, safety or 0,
        )

        return {
            "success": True,
            "baseline": {
                "avg_los": los,
                "avg_delay_sec": float(avg_delay) if avg_delay else None,
                "avg_queue_length_m": float(avg_queue) if avg_queue else None,
                "throughput_vph": throughput,
                "safety_score": float(safety) if safety else None,
                "pedestrian_los": ped_los,
                "conflict_points": conflict_pts,
                "link_count": len(links),
                "junction_count": len(junctions),
            },
        }

    # ------------------------------------------------------------------
    # Data loading helpers
    # ------------------------------------------------------------------

    async def _load_corridor(self, job_id: uuid.UUID) -> Optional[Corridor]:
        result = await self.session.execute(
            select(Corridor).where(Corridor.job_id == job_id)
        )
        return result.scalar_one_or_none()

    async def _load_links(self, corridor_id: uuid.UUID) -> list[CorridorLink]:
        result = await self.session.execute(
            select(CorridorLink).where(CorridorLink.corridor_id == corridor_id)
        )
        return list(result.scalars().all())

    async def _load_junctions(self, corridor_id: uuid.UUID) -> list[CorridorJunction]:
        result = await self.session.execute(
            select(CorridorJunction).where(CorridorJunction.corridor_id == corridor_id)
        )
        return list(result.scalars().all())

    async def _load_physics(self, job_id: uuid.UUID) -> list[PhysicsResult]:
        result = await self.session.execute(
            select(PhysicsResult).where(PhysicsResult.job_id == job_id)
        )
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # Metric computation
    # ------------------------------------------------------------------

    @staticmethod
    def _compute_avg_delay(
        links: list[CorridorLink],
        physics: list[PhysicsResult],
    ) -> Optional[float]:
        """Average delay per link based on queue spillback time."""
        if not physics:
            # Fallback: estimate from capacity vs free-flow speed
            delays = []
            for link in links:
                if link.free_flow_speed and link.capacity_vph and link.current_aadt:
                    vc_ratio = (link.current_aadt / 24) / link.capacity_vph
                    # Webster delay formula (simplified)
                    cycle_sec = 90  # assumed signal cycle
                    green_ratio = 0.45
                    d1 = (cycle_sec * (1 - green_ratio) ** 2) / (2 * (1 - min(vc_ratio, 0.95) * green_ratio))
                    delays.append(d1)
            return sum(delays) / len(delays) if delays else 30.0  # default

        cascade_times = [
            float(p.cascade_time_min) * 60  # convert min→sec
            for p in physics
            if p.cascade_time_min is not None
        ]
        if cascade_times:
            return sum(cascade_times) / len(cascade_times)
        return 30.0

    @staticmethod
    def _compute_avg_queue(physics: list[PhysicsResult]) -> Optional[float]:
        """Average queue length across all links (metres)."""
        queues = [
            float(p.queue_length_m) for p in physics if p.queue_length_m is not None
        ]
        if queues:
            return sum(queues) / len(queues)
        return None

    @staticmethod
    def _compute_throughput(links: list[CorridorLink]) -> Optional[int]:
        """Sum of capacities across corridor (veh/hr)."""
        caps = [link.capacity_vph for link in links if link.capacity_vph]
        return sum(caps) if caps else None

    @staticmethod
    def _compute_safety_score(
        conflict_points: int,
        avg_delay: Optional[float],
        physics: list[PhysicsResult],
    ) -> float:
        """
        Composite safety score 0-100.  Higher = safer.

        Penalises:
        - High conflict points  (max -40)
        - High delay            (max -20)
        - Critical wave speeds  (max -25)
        - Braess paradox risk   (max -15)
        """
        score = 100.0

        # Conflict points penalty (4-arm signal = 32 → ~25 pt loss)
        score -= min(40.0, conflict_points * 0.8)

        # Delay penalty
        if avg_delay and avg_delay > 20:
            score -= min(20.0, (avg_delay - 20) * 0.4)

        # Critical shockwave penalty
        critical_count = sum(1 for p in physics if p.is_critical)
        score -= min(25.0, critical_count * 5.0)

        # Braess paradox penalty
        braess_risks = [float(p.paradox_risk) for p in physics if p.paradox_risk]
        if braess_risks:
            max_risk = max(braess_risks)
            score -= max_risk * 15.0

        return max(0.0, round(score, 2))

    @staticmethod
    def _build_physics_snapshot(
        links: list[CorridorLink],
        physics: list[PhysicsResult],
        junctions: list[CorridorJunction],
    ) -> dict[str, Any]:
        """Build JSON snapshot of physics results for storage."""
        link_data = []
        physics_by_link = {p.link_id: p for p in physics}

        for link in links:
            p = physics_by_link.get(link.id)
            link_data.append({
                "link_id": link.id,
                "highway_type": link.highway_type,
                "length_m": float(link.length_m) if link.length_m else None,
                "lane_count": link.lane_count,
                "capacity_vph": link.capacity_vph,
                "free_flow_speed": link.free_flow_speed,
                "wave_speed": float(p.wave_speed) if p and p.wave_speed else None,
                "queue_length_m": float(p.queue_length_m) if p and p.queue_length_m else None,
                "paradox_risk": float(p.paradox_risk) if p and p.paradox_risk else None,
            })

        junction_data = [
            {
                "id": j.id,
                "junction_type": j.junction_type,
                "control_type": j.control_type,
                "conflict_points": _estimate_conflict_points(j),
            }
            for j in junctions
        ]

        return {
            "links": link_data,
            "junctions": junction_data,
        }
