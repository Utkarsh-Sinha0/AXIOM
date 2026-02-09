"""
AXIOM Urban V2.0 - LWR Shockwave Model

Implements the Lighthill-Whitham-Richards model with Greenshields 
fundamental diagram for traffic flow analysis.

Theory:
- Greenshields model: u(k) = u_f * (1 - k/k_jam)
  where u = speed, k = density, u_f = free flow speed, k_jam = jam density

- Flow: q(k) = u(k) * k = u_f * k * (1 - k/k_jam)

- Shockwave speed: w = (q2 - q1) / (k2 - k1)
  Negative shockwave = upstream propagation (queue forming)
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np


@dataclass
class LinkAnalysisResult:
    """Result of LWR analysis for a single link."""
    
    link_id: int
    wave_speed: float          # km/hr (negative = upstream)
    density_critical: float    # vehicles/km (at critical density)
    queue_length_m: float      # estimated queue length
    cascade_time_min: float    # time to reach upstream junction
    is_critical: bool          # True if wave_speed < threshold


class LWRModel:
    """
    Lighthill-Whitham-Richards traffic flow model.
    
    Uses Greenshields fundamental diagram for speed-density relationship.
    
    Args:
        u_f: Free flow speed in km/hr (default: 60)
        k_jam: Jam density in vehicles/km/lane (default: 120)
        critical_threshold: Shockwave speed threshold for critical links (default: -15)
    """
    
    def __init__(
        self,
        u_f: float = 60.0,
        k_jam: float = 120.0,
        critical_threshold: float = -15.0,
    ):
        self.u_f = u_f
        self.k_jam = k_jam
        self.critical_threshold = critical_threshold
        
        # Derived values
        self.k_critical = k_jam / 2  # Critical density
        self.q_max = u_f * k_jam / 4  # Maximum flow (capacity)
    
    def speed(self, k: float) -> float:
        """
        Calculate speed from density using Greenshields model.
        
        u(k) = u_f * (1 - k/k_jam)
        
        Args:
            k: Density in vehicles/km
        
        Returns:
            Speed in km/hr
        """
        if k < 0:
            k = 0
        if k > self.k_jam:
            k = self.k_jam
        return self.u_f * (1 - k / self.k_jam)
    
    def flow(self, k: float) -> float:
        """
        Calculate flow from density.
        
        q(k) = u(k) * k = u_f * k * (1 - k/k_jam)
        
        Args:
            k: Density in vehicles/km
        
        Returns:
            Flow in vehicles/hr
        """
        return self.speed(k) * k
    
    def density_from_flow(self, q: float) -> Tuple[float, float]:
        """
        Calculate density from flow (two solutions possible).
        
        Solving q = u_f * k * (1 - k/k_jam) for k:
        k = (k_jam / 2) * (1 ± sqrt(1 - 4q/(u_f * k_jam)))
        
        Args:
            q: Flow in vehicles/hr
        
        Returns:
            Tuple of (k_uncongested, k_congested)
        """
        q_max = self.u_f * self.k_jam / 4
        
        if q > q_max:
            # Flow exceeds capacity - use jam density
            return (self.k_critical, self.k_jam)
        
        if q <= 0:
            return (0, self.k_jam)
        
        discriminant = 1 - 4 * q / (self.u_f * self.k_jam)
        if discriminant < 0:
            discriminant = 0
        
        sqrt_disc = np.sqrt(discriminant)
        k_low = (self.k_jam / 2) * (1 - sqrt_disc)  # Uncongested
        k_high = (self.k_jam / 2) * (1 + sqrt_disc)  # Congested
        
        return (k_low, k_high)
    
    def shockwave_speed(self, k1: float, k2: float) -> float:
        """
        Calculate shockwave speed between two traffic states.
        
        w = (q2 - q1) / (k2 - k1)
        
        Negative shockwave speed indicates upstream propagation (queue forming).
        
        Args:
            k1: Density of state 1 (vehicles/km)
            k2: Density of state 2 (vehicles/km)
        
        Returns:
            Shockwave speed in km/hr
        """
        if abs(k2 - k1) < 1e-6:
            # Same density - no shockwave
            return 0
        
        q1 = self.flow(k1)
        q2 = self.flow(k2)
        
        return (q2 - q1) / (k2 - k1)
    
    def analyze_link(
        self,
        link_id: int,
        q_in: float,
        q_out: float,
        length_m: float,
        lane_count: int = 2,
    ) -> LinkAnalysisResult:
        """
        Analyze a single link for shockwave behavior.
        
        Compares incoming and outgoing flow to determine if a bottleneck
        exists and calculates the resulting shockwave.
        
        Args:
            link_id: Unique identifier for the link
            q_in: Incoming flow (vehicles/hr)
            q_out: Outgoing flow/capacity (vehicles/hr)
            length_m: Link length in meters
            lane_count: Number of lanes
        
        Returns:
            LinkAnalysisResult with shockwave metrics
        """
        # Normalize flow per lane
        q_in_per_lane = q_in / lane_count
        q_out_per_lane = q_out / lane_count
        
        # Get densities for incoming and outgoing states
        k_in_low, k_in_high = self.density_from_flow(q_in_per_lane)
        k_out_low, k_out_high = self.density_from_flow(q_out_per_lane)
        
        # Determine traffic state transition
        if q_in <= q_out:
            # No bottleneck - free flow
            wave_speed = 0
            queue_length = 0
            cascade_time = 0
        else:
            # Bottleneck - queue forming
            # Upstream state is congested (high density)
            # Downstream is at capacity (critical density)
            k_upstream = k_in_high
            k_downstream = self.k_critical
            
            wave_speed = self.shockwave_speed(k_downstream, k_upstream)
            
            # Estimate queue length based on density difference
            delta_k = k_upstream - k_downstream
            queue_length = max(0, delta_k * (length_m / 1000) * lane_count)
            
            # Time for queue to reach upstream junction
            if wave_speed < 0:
                cascade_time = abs(length_m / 1000 / wave_speed) * 60  # minutes
            else:
                cascade_time = 0
        
        is_critical = wave_speed < self.critical_threshold
        
        return LinkAnalysisResult(
            link_id=link_id,
            wave_speed=wave_speed,
            density_critical=self.k_critical,
            queue_length_m=queue_length,
            cascade_time_min=cascade_time,
            is_critical=is_critical,
        )
    
    def analyze_batch(
        self,
        links: List[dict],
    ) -> List[LinkAnalysisResult]:
        """
        Analyze multiple links in batch.
        
        Uses NumPy for vectorized computation when possible.
        
        Args:
            links: List of dicts with keys:
                   link_id, flow_in_vph, flow_out_vph, length_m, lane_count
        
        Returns:
            List of LinkAnalysisResult for each link
        """
        results = []
        
        for link in links:
            result = self.analyze_link(
                link_id=link["link_id"],
                q_in=link.get("flow_in_vph", 1000),
                q_out=link.get("flow_out_vph", 800),
                length_m=link.get("length_m", 500),
                lane_count=link.get("lane_count", 2),
            )
            results.append(result)
        
        return results
    
    def get_critical_links(
        self,
        results: List[LinkAnalysisResult],
    ) -> List[int]:
        """
        Extract IDs of critical links from results.
        
        Args:
            results: List of analysis results
        
        Returns:
            List of link IDs with wave_speed < critical_threshold
        """
        return [r.link_id for r in results if r.is_critical]
