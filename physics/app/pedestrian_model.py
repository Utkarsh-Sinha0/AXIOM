"""
AXIOM Urban V3.0 - Pedestrian and NMT Flow Model

Sprint 3 Task S3-T2: Account for pedestrian crossing times and non-motorized traffic.
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class PedestrianLOS(str, Enum):
    """Pedestrian Level of Service grades (HCM 2010)."""
    
    A = "A"  # Free flow, no conflicts
    B = "B"  # Stable flow, minor conflicts
    C = "C"  # Stable flow, moderate conflicts
    D = "D"  # Restricted flow, frequent conflicts
    E = "E"  # Near capacity, major conflicts
    F = "F"  # Breakdown, severe conflicts


class CrossingType(str, Enum):
    """Type of pedestrian crossing."""
    
    SIGNALIZED = "signalized"
    UNSIGNALIZED = "unsignalized"
    ZEBRA = "zebra"          # Marked crosswalk
    PELICAN = "pelican"      # Pedestrian-activated signal
    GRADE_SEPARATED = "grade_separated"


@dataclass
class PedestrianParameters:
    """Input parameters for pedestrian analysis."""
    
    crossing_width_m: float           # Width of crossing
    crossing_length_m: float          # Length of crossing (road width)
    pedestrian_volume_pph: float      # Pedestrians per hour
    vehicle_volume_vph: float         # Conflicting vehicle volume
    crossing_type: CrossingType
    
    # Signal timing (for signalized crossings)
    pedestrian_green_sec: float = 0.0
    cycle_time_sec: float = 90.0
    
    # Pedestrian characteristics
    walking_speed_mps: float = 1.2    # Default 1.2 m/s (HCM)
    reaction_time_sec: float = 3.0    # Pedestrian startup time


@dataclass
class NMTParameters:
    """Parameters for non-motorized traffic (bicycles, rickshaws, etc.)."""
    
    nmt_volume_vph: float             # NMT vehicles per hour
    nmt_speed_kmph: float = 15.0      # Average NMT speed
    nmt_lane_width_m: float = 1.5     # NMT lane width
    shared_lane: bool = False         # True if NMT shares lane with vehicles
    crossing_distance_m: float = 0.0  # Distance NMT needs to cross


@dataclass
class PedestrianResult:
    """Result of pedestrian analysis."""
    
    min_crossing_time_sec: float      # Minimum time to cross
    pedestrian_delay_sec: float       # Average pedestrian delay
    vehicle_delay_sec: float          # Delay caused to vehicles
    conflict_rate: float              # Conflicts per hour
    los_grade: PedestrianLOS
    crossing_capacity_pph: int        # Maximum pedestrians per hour
    recommendations: list[str]


@dataclass
class NMTResult:
    """Result of NMT analysis."""
    
    nmt_delay_sec: float              # Average NMT delay
    vehicle_delay_sec: float          # Delay caused to vehicles by NMT
    conflict_rate: float              # NMT-vehicle conflicts per hour
    friction_factor: float            # Capacity reduction factor (0-1)
    recommendations: list[str]


class PedestrianModel:
    """
    Pedestrian crossing and conflict analysis.
    
    Calculates crossing times, delays, and LOS for
    pedestrians at signalized and unsignalized crossings.
    """
    
    # Pedestrian LOS thresholds (delay in seconds)
    PED_LOS_THRESHOLDS = [
        (10, PedestrianLOS.A),
        (20, PedestrianLOS.B),
        (30, PedestrianLOS.C),
        (40, PedestrianLOS.D),
        (60, PedestrianLOS.E),
        (float("inf"), PedestrianLOS.F),
    ]
    
    def analyze_crossing(self, params: PedestrianParameters) -> PedestrianResult:
        """
        Analyze pedestrian crossing performance.
        
        Args:
            params: Crossing parameters
            
        Returns:
            PedestrianResult with crossing analysis
        """
        # Minimum crossing time
        min_crossing_time = self._calculate_crossing_time(params)
        
        if params.crossing_type == CrossingType.SIGNALIZED:
            result = self._analyze_signalized(params, min_crossing_time)
        elif params.crossing_type == CrossingType.GRADE_SEPARATED:
            result = self._analyze_grade_separated(params)
        else:
            result = self._analyze_unsignalized(params, min_crossing_time)
        
        return result
    
    def _calculate_crossing_time(self, params: PedestrianParameters) -> float:
        """
        Calculate minimum pedestrian crossing time.
        
        Uses HCM formula: t_cross = L/S + reaction time
        """
        base_time = params.crossing_length_m / params.walking_speed_mps
        return base_time + params.reaction_time_sec
    
    def _analyze_signalized(
        self,
        params: PedestrianParameters,
        min_crossing_time: float,
    ) -> PedestrianResult:
        """Analyze signalized pedestrian crossing."""
        
        # Check if pedestrian phase is adequate
        if params.pedestrian_green_sec < min_crossing_time:
            crossing_adequate = False
            effective_green = params.pedestrian_green_sec
        else:
            crossing_adequate = True
            effective_green = params.pedestrian_green_sec
        
        # Average pedestrian delay (uniform arrival assumption)
        # d_p = 0.5 * (C - g_p)^2 / C
        red_time = params.cycle_time_sec - effective_green
        avg_delay = 0.5 * (red_time ** 2) / params.cycle_time_sec
        
        # Vehicle delay from pedestrian phase
        # Simplified: assume some vehicle phases are blocked
        phase_ratio = effective_green / params.cycle_time_sec
        vehicle_delay = phase_ratio * 5  # 5 sec average per vehicle
        
        # Conflict rate (minimal for signalized)
        conflict_rate = 0.05 * params.pedestrian_volume_pph * params.vehicle_volume_vph / 10000
        
        # Crossing capacity
        capacity = self._calculate_crossing_capacity(params, effective_green)
        
        # LOS
        los = self._get_pedestrian_los(avg_delay)
        
        # Recommendations
        recommendations = []
        if not crossing_adequate:
            recommendations.append(
                f"Increase pedestrian green to at least {min_crossing_time:.0f}s"
            )
        if avg_delay > 40:
            recommendations.append("Consider pedestrian-only phase")
        if params.pedestrian_volume_pph > capacity * 0.8:
            recommendations.append("Widen crossing or add parallel crossing")
        
        return PedestrianResult(
            min_crossing_time_sec=min_crossing_time,
            pedestrian_delay_sec=avg_delay,
            vehicle_delay_sec=vehicle_delay,
            conflict_rate=conflict_rate,
            los_grade=los,
            crossing_capacity_pph=capacity,
            recommendations=recommendations,
        )
    
    def _analyze_unsignalized(
        self,
        params: PedestrianParameters,
        min_crossing_time: float,
    ) -> PedestrianResult:
        """Analyze unsignalized pedestrian crossing."""
        
        # Critical gap for pedestrians
        t_c = min_crossing_time + 2  # Additional safety margin
        
        # Vehicle headway
        if params.vehicle_volume_vph > 0:
            avg_headway = 3600 / params.vehicle_volume_vph
        else:
            avg_headway = float("inf")
        
        # Probability of acceptable gap (Poisson)
        if avg_headway > 0:
            gap_probability = math.exp(-params.vehicle_volume_vph * t_c / 3600)
        else:
            gap_probability = 1.0
        
        # Average pedestrian delay (HCM formula for unsignalized)
        if gap_probability > 0.01:
            avg_delay = (1 / gap_probability - 1) * t_c / 2
        else:
            avg_delay = 120  # Very high delay
        
        avg_delay = min(avg_delay, 120)  # Cap at 2 minutes
        
        # Vehicle delay (minimal for unsignalized unless high ped volume)
        vehicle_delay = (params.pedestrian_volume_pph / 3600) * min_crossing_time * 0.5
        
        # Conflict rate
        conflict_rate = (
            params.pedestrian_volume_pph * params.vehicle_volume_vph / 10000
        ) * (1 - gap_probability)
        
        # Capacity (lower for unsignalized)
        capacity = int(1200 * params.crossing_width_m * gap_probability)
        
        los = self._get_pedestrian_los(avg_delay)
        
        recommendations = []
        if avg_delay > 30:
            recommendations.append("Consider signalizing crossing")
        if conflict_rate > 5:
            recommendations.append("Add pedestrian refuge island")
        if params.vehicle_volume_vph > 500:
            recommendations.append("Install speed calming measures")
        
        return PedestrianResult(
            min_crossing_time_sec=min_crossing_time,
            pedestrian_delay_sec=avg_delay,
            vehicle_delay_sec=vehicle_delay,
            conflict_rate=conflict_rate,
            los_grade=los,
            crossing_capacity_pph=capacity,
            recommendations=recommendations,
        )
    
    def _analyze_grade_separated(
        self,
        params: PedestrianParameters,
    ) -> PedestrianResult:
        """Analyze grade-separated crossing (overpass/underpass)."""
        
        # No vehicle conflicts, but additional walking distance
        # Assume 50m extra distance for grade change
        extra_distance = 50
        crossing_time = (params.crossing_length_m + extra_distance) / params.walking_speed_mps
        
        return PedestrianResult(
            min_crossing_time_sec=crossing_time,
            pedestrian_delay_sec=crossing_time - params.crossing_length_m / params.walking_speed_mps,
            vehicle_delay_sec=0.0,
            conflict_rate=0.0,
            los_grade=PedestrianLOS.A,
            crossing_capacity_pph=3600,  # High capacity
            recommendations=["Ensure accessibility for disabled users"],
        )
    
    def _calculate_crossing_capacity(
        self,
        params: PedestrianParameters,
        green_time: float,
    ) -> int:
        """Calculate pedestrian crossing capacity."""
        # HCM: 75 peds/m/min at LOS C
        flow_rate = 75  # peds per meter width per minute of green
        
        green_per_hour = (green_time / params.cycle_time_sec) * 60  # minutes of green per hour
        
        capacity = flow_rate * params.crossing_width_m * green_per_hour
        return int(capacity)
    
    def _get_pedestrian_los(self, delay_sec: float) -> PedestrianLOS:
        """Get pedestrian LOS from delay."""
        for threshold, los in self.PED_LOS_THRESHOLDS:
            if delay_sec <= threshold:
                return los
        return PedestrianLOS.F


class NMTModel:
    """
    Non-motorized traffic flow analysis.
    
    Accounts for bicycles, rickshaws, and other slow-moving
    vehicles that affect mixed traffic flow.
    """
    
    def analyze_nmt_flow(
        self,
        nmt_params: NMTParameters,
        vehicle_volume_vph: float,
    ) -> NMTResult:
        """
        Analyze NMT impact on traffic flow.
        
        Args:
            nmt_params: NMT parameters
            vehicle_volume_vph: Motorized vehicle volume
            
        Returns:
            NMTResult with impact analysis
        """
        # Speed differential causes friction
        vehicle_speed_kmph = 40  # Assumed average
        speed_diff = vehicle_speed_kmph - nmt_params.nmt_speed_kmph
        
        if nmt_params.shared_lane:
            friction = self._calculate_shared_lane_friction(
                nmt_params, vehicle_volume_vph, speed_diff
            )
        else:
            friction = self._calculate_separated_lane_friction(
                nmt_params, vehicle_volume_vph
            )
        
        # NMT delay from interactions
        nmt_delay = speed_diff * 0.1 + 5  # Base delay
        
        # Vehicle delay from NMT
        if nmt_params.shared_lane:
            vehicle_delay = friction.friction_factor * 10  # Up to 10 sec
        else:
            vehicle_delay = friction.friction_factor * 2  # Minimal
        
        # Conflict rate
        if nmt_params.shared_lane:
            conflict_rate = nmt_params.nmt_volume_vph * vehicle_volume_vph / 5000
        else:
            conflict_rate = nmt_params.nmt_volume_vph * 0.01  # Crossing conflicts only
        
        recommendations = friction.recommendations
        
        return NMTResult(
            nmt_delay_sec=nmt_delay,
            vehicle_delay_sec=vehicle_delay,
            conflict_rate=conflict_rate,
            friction_factor=friction.friction_factor,
            recommendations=recommendations,
        )
    
    def _calculate_shared_lane_friction(
        self,
        params: NMTParameters,
        vehicle_volume: float,
        speed_diff: float,
    ) -> "FrictionResult":
        """Calculate friction for shared lane operation."""
        # Friction increases with NMT proportion and speed differential
        nmt_proportion = params.nmt_volume_vph / max(vehicle_volume + params.nmt_volume_vph, 1)
        
        speed_factor = min(speed_diff / 30, 1.0)  # Normalize to 30 km/h diff
        
        friction = nmt_proportion * speed_factor * 0.5  # Max 50% capacity reduction
        
        recommendations = []
        if friction > 0.3:
            recommendations.append("Provide dedicated NMT lane")
        if nmt_proportion > 0.2:
            recommendations.append("Consider traffic calming to reduce speed differential")
        if speed_diff > 25:
            recommendations.append("Grade-separated NMT infrastructure recommended")
        
        return FrictionResult(friction_factor=friction, recommendations=recommendations)
    
    def _calculate_separated_lane_friction(
        self,
        params: NMTParameters,
        vehicle_volume: float,
    ) -> "FrictionResult":
        """Calculate friction for separated NMT lane."""
        # Minimal friction, mainly at intersections
        friction = 0.05  # 5% capacity reduction for crossing conflicts
        
        recommendations = []
        if params.crossing_distance_m > 10:
            recommendations.append("Add dedicated NMT signal phase")
        
        return FrictionResult(friction_factor=friction, recommendations=recommendations)


@dataclass
class FrictionResult:
    """Internal result for friction calculation."""
    friction_factor: float
    recommendations: list[str]
