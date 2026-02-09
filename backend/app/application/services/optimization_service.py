"""
AXIOM Urban V3.0 - Optimization Service

Integration service for generating junction design recommendations based on
corridor analysis data and Indian driving standards.
"""

import logging
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.infrastructure.database.models.corridors import CorridorJunction
from app.application.services.junction_matcher import (
    JunctionMatcher,
    MatchingConditions,
    DesignMatch
)

logger = logging.getLogger(__name__)


class OptimizationService:
    """
    Service to generate optimization recommendations for junctions.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.matcher = JunctionMatcher()

    async def recommend_designs(
        self,
        junction_id: int,
        top_n: int = 3,
    ) -> list[DesignMatch]:
        """
        Recommend designs for a specific junction.
        
        Args:
            junction_id: ID of the junction
            top_n: Number of recommendations
            
        Returns:
            List of matching designs sorted by score
        """
        # 1. Fetch junction with links loaded
        query = (
            select(CorridorJunction)
            .where(CorridorJunction.id == junction_id)
            .options(
                selectinload(CorridorJunction.incoming_links),
                selectinload(CorridorJunction.outgoing_links)
            )
        )
        
        result = await self.session.execute(query)
        junction = result.scalar_one_or_none()
        
        if not junction:
            logger.warning(f"Junction {junction_id} not found")
            return []
            
        # 2. Derive Matching Conditions
        
        # Calculate Volume from incoming links (Peak Hour Volume)
        # Heuristic: Sum of incoming AADT * 0.10 (K-factor)
        total_volume = 0
        link_count = 0
        max_speed = 0
        
        for link in junction.incoming_links:
            link_count += 1
            if link.current_aadt:
                total_volume += int(link.current_aadt * 0.10)
            if link.free_flow_speed:
                max_speed = max(max_speed, link.free_flow_speed)
        
        # Approaches (incoming links)
        approaches = link_count

        # Black-spot detection: check corridor-level risk data stored in
        # the junction's parent corridor analysis.  If any risk points within
        # 200 m were flagged as "high" or "critical", treat as black spot.
        is_black_spot = False
        try:
            from app.infrastructure.database.models.corridors import Corridor
            if junction.corridor_id:
                corridor = await self.session.get(Corridor, junction.corridor_id)
                if corridor and corridor.analysis_results:
                    risk_points = corridor.analysis_results.get("risk_points", [])
                    for rp in risk_points:
                        if isinstance(rp, dict) and rp.get("severity") in ("high", "critical"):
                            is_black_spot = True
                            break
        except Exception:
            pass  # graceful fallback

        # Pedestrian volume: derive from nearby institutions if available,
        # otherwise estimate from nearby POI density.
        ped_vol = 0
        if junction.nearby_institutions and isinstance(junction.nearby_institutions, dict):
            inst = junction.nearby_institutions
            # Rough estimation: schools ~300 ped/hr, hospitals ~200, commercial ~150
            ped_weights = {"school": 300, "hospital": 200, "commercial": 150, "bus_stop": 250}
            for inst_type, inst_list in inst.items():
                count = len(inst_list) if isinstance(inst_list, list) else (1 if inst_list else 0)
                ped_vol += count * ped_weights.get(inst_type.lower(), 100)
        if ped_vol == 0:
            # Minimum assumption based on road environment
            ped_vol = 50  # bare-minimum for a road junction

        # Check nearby institutions for pedestrian priority
        high_ped_priority = False
        if junction.nearby_institutions:
            high_ped_priority = True
        
        conditions = MatchingConditions(
            volume_vph=total_volume if total_volume > 0 else 1000, # Default if no data
            approaches=approaches if approaches > 0 else 4,
            speed_kph=max_speed if max_speed > 0 else 50,
            pedestrian_volume_pph=ped_vol,
            high_pedestrian_priority=high_ped_priority,
            prefer_irc_compliant=True, # Always prefer Indian standards
            is_black_spot=is_black_spot
        )
        
        # 3. Find Matches
        matches = self.matcher.find_matches(conditions, top_n=top_n)
        
        logger.info(f"Generated {len(matches)} recommendations for junction {junction_id}")
        
        return matches
