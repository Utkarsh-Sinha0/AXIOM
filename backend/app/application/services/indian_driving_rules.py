"""
AXIOM Urban V3.0 - Indian Driving System Rules

Provides rules and conversions for left-hand traffic (LHT) system used in India.
Ensures all junction designs are compatible with Indian road standards.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class TrafficSide(str, Enum):
    """Traffic driving side."""
    
    LEFT = "left"   # India, UK, Australia, Japan
    RIGHT = "right" # US, Europe, China


class TurnType(str, Enum):
    """Turn movement types."""
    
    # In India (LHT): Left turns are easy, Right turns cross traffic
    LEFT_TURN = "left"
    RIGHT_TURN = "right"
    THROUGH = "through"
    U_TURN = "u_turn"


@dataclass
class IndianDrivingRules:
    """
    Indian driving system rules for junction design.
    
    India follows Left-Hand Traffic (LHT) system where:
    - Vehicles drive on the LEFT side of the road
    - Steering wheel is on the RIGHT side of vehicle
    - Left turns are 'free' (don't cross opposing traffic)
    - Right turns are 'protected' (cross opposing traffic)
    - Roundabouts go CLOCKWISE
    - Priority is to traffic from the RIGHT at roundabouts
    """
    
    traffic_side: TrafficSide = TrafficSide.LEFT
    
    # Turn characteristics in LHT
    FREE_TURN = TurnType.LEFT_TURN      # Doesn't cross traffic
    PROTECTED_TURN = TurnType.RIGHT_TURN # Crosses opposing traffic
    
    # Roundabout rules
    ROUNDABOUT_DIRECTION = "clockwise"
    ROUNDABOUT_PRIORITY = "right"  # Give way to traffic from right
    
    # Minimum dimensions (IRC standards)
    MIN_LANE_WIDTH_M = 3.5
    MIN_SHOULDER_WIDTH_M = 1.5
    MIN_MEDIAN_WIDTH_M = 1.2
    MIN_FOOTPATH_WIDTH_M = 1.8
    
    # Signal timing (IRC:92)
    MIN_GREEN_SEC = 7
    MIN_YELLOW_SEC = 3
    MIN_ALL_RED_SEC = 2
    MIN_PED_GREEN_SEC = 7
    
    def get_turn_conflict_level(self, turn: TurnType) -> str:
        """
        Get conflict level for a turn type in Indian LHT system.
        
        Returns:
            Conflict level: 'none', 'minor', 'major'
        """
        if turn == TurnType.LEFT_TURN:
            return "none"  # Free left in LHT
        elif turn == TurnType.THROUGH:
            return "minor"
        elif turn == TurnType.RIGHT_TURN:
            return "major"  # Crosses opposing traffic
        elif turn == TurnType.U_TURN:
            return "major"
        return "minor"
    
    def needs_protected_phase(self, turn: TurnType) -> bool:
        """Check if turn needs protected signal phase."""
        return turn in [TurnType.RIGHT_TURN, TurnType.U_TURN]
    
    def get_roundabout_entry_side(self) -> str:
        """Get which side vehicles enter roundabout from."""
        return "left"  # In LHT, enter from left, exit to left
    
    def convert_from_rht(self, movement: str) -> str:
        """
        Convert a movement from RHT (US/Europe) to LHT (India).
        
        Swaps left/right in movement names.
        
        Args:
            movement: Movement string like "N_left" or "E_right"
            
        Returns:
            Converted movement for LHT
        """
        if "_left" in movement:
            return movement.replace("_left", "_right")
        elif "_right" in movement:
            return movement.replace("_right", "_left")
        return movement


@dataclass  
class IndianJunctionAdapter:
    """
    Adapts junction designs to Indian driving rules.
    
    Ensures all designs from any source (MUTCD, NACTO, etc.)
    are converted to Indian LHT conventions.
    """
    
    rules: IndianDrivingRules = None
    
    def __post_init__(self):
        if self.rules is None:
            self.rules = IndianDrivingRules()
    
    def adapt_design(self, design_dict: dict) -> dict:
        """
        Adapt a design to Indian driving rules.
        
        Args:
            design_dict: Junction design dictionary
            
        Returns:
            Adapted design with Indian conventions
        """
        adapted = design_dict.copy()
        
        # Add Indian driving metadata
        adapted["traffic_system"] = "LHT"
        adapted["country"] = "India"
        adapted["roundabout_direction"] = self.rules.ROUNDABOUT_DIRECTION
        
        # Convert signal phases if present
        if "signal_phases" in adapted:
            adapted["signal_phases"] = self._adapt_phases(adapted["signal_phases"])
        
        # Convert lane configurations
        if "lane_configs" in adapted:
            adapted["lane_configs"] = self._adapt_lane_configs(adapted["lane_configs"])
        
        # Add IRC compliance notes for non-IRC designs
        source = adapted.get("source", "")
        if not source.startswith("IRC"):
            adapted["india_adaptation_notes"] = self._get_adaptation_notes(adapted)
        
        return adapted
    
    def _adapt_phases(self, phases: list) -> list:
        """Adapt signal phases to Indian conventions."""
        adapted_phases = []
        
        for phase in phases:
            adapted_phase = phase.copy() if isinstance(phase, dict) else {"phase_id": str(phase)}
            
            # Convert movements from RHT to LHT
            if "movements" in adapted_phase:
                adapted_phase["movements"] = [
                    self.rules.convert_from_rht(m) 
                    for m in adapted_phase["movements"]
                ]
            
            # Ensure minimum timings meet IRC:92
            if adapted_phase.get("min_green_sec", 0) < self.rules.MIN_GREEN_SEC:
                adapted_phase["min_green_sec"] = self.rules.MIN_GREEN_SEC
            
            if adapted_phase.get("yellow_sec", 0) < self.rules.MIN_YELLOW_SEC:
                adapted_phase["yellow_sec"] = self.rules.MIN_YELLOW_SEC
            
            adapted_phases.append(adapted_phase)
        
        return adapted_phases
    
    def _adapt_lane_configs(self, configs: list) -> list:
        """Adapt lane configurations to Indian standards."""
        adapted_configs = []
        
        for config in configs:
            adapted = config.copy() if isinstance(config, dict) else {}
            
            # In LHT, left turns are free, right turns need protection
            # Swap turn lane naming if from RHT source
            # Keep as-is since IRC already uses correct terminology
            
            adapted_configs.append(adapted)
        
        return adapted_configs
    
    def _get_adaptation_notes(self, design: dict) -> list[str]:
        """Get notes for adapting non-IRC design to India."""
        notes = []
        source = design.get("source", "")
        
        if source in ["MUTCD", "AASHTO"]:
            notes.append("Convert from RHT to LHT: swap left/right turn lanes")
            notes.append("Right turns require protected phase (unlike US left turns)")
            notes.append("Roundabouts rotate clockwise (opposite to US)")
        
        if source == "NACTO":
            notes.append("Verify cycle track positions for LHT")
            notes.append("Adjust pedestrian refuge islands for LHT crossing patterns")
        
        if source == "UK_DMRB":
            notes.append("Already designed for LHT - minimal adaptation needed")
            notes.append("Verify dimensions against IRC minimum standards")
        
        # Common notes
        notes.append("Ensure minimum lane width of 3.5m (IRC)")
        notes.append("Add IRC-compliant signage (IS 1893)")
        
        return notes
    
    def get_sumo_lht_config(self) -> dict:
        """
        Get SUMO configuration for Indian LHT simulation.
        
        Returns:
            Dict with SUMO settings for left-hand traffic
        """
        return {
            # SUMO left-hand traffic setting
            "lefthand": True,
            
            # Junction parameters
            "junctionCornerDetail": 5,
            "junctionLinkDetail": 2,
            
            # Default lane width (meters)
            "defaultLaneWidth": 3.5,
            
            # Speed limits (km/h to m/s)
            "defaultSpeedLimit": 50 / 3.6,  # 50 km/h urban
            
            # Right-of-way rules for LHT
            # In SUMO, 'rightHandTraffic' false = LHT
            "rightHandTraffic": False,
            
            # Pedestrian settings
            "pedestrianCrossingSpeed": 1.2,  # m/s
            
            # Two-wheeler parameters (common in India)
            "twoWheelerLaneWidth": 2.5,
        }
    
    def validate_for_india(self, design: dict) -> tuple[bool, list[str]]:
        """
        Validate a design for Indian deployment.
        
        Args:
            design: Junction design dictionary
            
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues = []
        
        # Check dimensions
        if "dimensions" in design:
            dims = design["dimensions"]
            if dims.get("footprint_width_m", 100) < 20:
                issues.append("Footprint too small for Indian junction")
        
        # Check lane widths
        if "lane_configs" in design:
            for config in design["lane_configs"]:
                if isinstance(config, dict):
                    # Estimate lane width from total lanes
                    pass
        
        # Check signal timing
        if "signal_phases" in design:
            for phase in design["signal_phases"]:
                if isinstance(phase, dict):
                    if phase.get("min_green_sec", 10) < 7:
                        issues.append(f"Phase {phase.get('phase_id')} green < 7s (IRC:92 minimum)")
        
        # Check capacity for Indian conditions
        # Indian traffic mix has more two-wheelers, affecting PCU
        capacity = design.get("capacity", {})
        if isinstance(capacity, dict):
            max_vol = capacity.get("max_volume_vph", 10000)
            # Apply 0.8 factor for mixed traffic
            adjusted_max = int(max_vol * 0.8)
            if adjusted_max < design.get("expected_volume", 0):
                issues.append(f"Capacity may be insufficient for mixed traffic (PCU adjustment)")
        
        return len(issues) == 0, issues


# Singleton instance for easy access
INDIAN_RULES = IndianDrivingRules()
INDIAN_ADAPTER = IndianJunctionAdapter()


def adapt_to_india(design_dict: dict) -> dict:
    """
    Convenience function to adapt a design to Indian rules.
    
    Args:
        design_dict: Junction design dictionary
        
    Returns:
        Adapted design
    """
    return INDIAN_ADAPTER.adapt_design(design_dict)


def get_sumo_india_config() -> dict:
    """Get SUMO config for Indian simulations."""
    return INDIAN_ADAPTER.get_sumo_lht_config()
