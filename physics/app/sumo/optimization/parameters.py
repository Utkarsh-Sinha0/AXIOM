"""
AXIOM Urban V3.0 - Optimization Parameters

Sprint 5 Task S5-T1: Define parameter space for GA optimization.
"""

import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TurnLaneType(str, Enum):
    """Turn lane configurations."""
    
    NONE = "none"
    LEFT_ONLY = "left_only"
    RIGHT_ONLY = "right_only"
    LEFT_RIGHT = "left_right"
    LEFT_THROUGH = "left_through"
    RIGHT_THROUGH = "right_through"
    ALL = "all"


@dataclass
class ParameterBounds:
    """Bounds for optimization parameters."""
    
    # Signal timing bounds
    cycle_time_min: int = 60
    cycle_time_max: int = 180
    
    green_split_min: float = 0.15  # 15% minimum green
    green_split_max: float = 0.65  # 65% maximum green
    
    # Lane configuration bounds
    lanes_min: int = 1
    lanes_max: int = 6
    
    # Pedestrian phase bounds
    ped_green_min: int = 10
    ped_green_max: int = 45
    
    def validate(self) -> bool:
        """Validate that bounds are sensible."""
        if self.cycle_time_min >= self.cycle_time_max:
            return False
        if self.green_split_min >= self.green_split_max:
            return False
        if self.lanes_min >= self.lanes_max:
            return False
        if self.green_split_min < 0 or self.green_split_max > 1:
            return False
        return True


@dataclass
class PhaseConfig:
    """Signal phase configuration."""
    
    phase_id: str
    green_split: float  # Fraction of cycle (0-1)
    min_green_sec: int = 10
    yellow_sec: int = 3
    all_red_sec: int = 2
    
    def get_green_time(self, cycle_time: int) -> float:
        """Calculate actual green time."""
        available = cycle_time - self.yellow_sec - self.all_red_sec
        return max(self.min_green_sec, available * self.green_split)


@dataclass
class ApproachConfig:
    """Configuration for one junction approach."""
    
    approach_id: str
    num_lanes: int = 2
    left_turn_lane: bool = False
    right_turn_lane: bool = False
    through_lanes: int = 1
    
    def total_lanes(self) -> int:
        """Calculate total lane count."""
        return (
            (1 if self.left_turn_lane else 0) +
            self.through_lanes +
            (1 if self.right_turn_lane else 0)
        )


@dataclass
class OptimizationParameters:
    """
    Complete parameter set for junction optimization.
    
    This is the "chromosome" in GA terminology.
    """
    
    # Signal timing
    cycle_time_sec: int = 90
    phases: list[PhaseConfig] = field(default_factory=list)
    
    # Lane configuration (per approach)
    approaches: list[ApproachConfig] = field(default_factory=list)
    
    # Pedestrian timing
    ped_green_sec: int = 20
    ped_crossing_time_sec: int = 15
    
    # Coordination (for arterials)
    offset_sec: int = 0
    
    def __post_init__(self):
        """Initialize default phases if empty."""
        if not self.phases:
            self.phases = [
                PhaseConfig("NS", 0.5),
                PhaseConfig("EW", 0.5),
            ]
        if not self.approaches:
            self.approaches = [
                ApproachConfig("N", 2),
                ApproachConfig("S", 2),
                ApproachConfig("E", 2),
                ApproachConfig("W", 2),
            ]
    
    @classmethod
    def default(cls) -> "OptimizationParameters":
        """Create default parameter set."""
        return cls(
            cycle_time_sec=90,
            phases=[
                PhaseConfig("NS", 0.5),
                PhaseConfig("EW", 0.5),
            ],
            approaches=[
                ApproachConfig("N", 2, True, False, 1),
                ApproachConfig("S", 2, True, False, 1),
                ApproachConfig("E", 2, False, True, 1),
                ApproachConfig("W", 2, False, True, 1),
            ],
            ped_green_sec=20,
        )
    
    @classmethod
    def random(cls, bounds: Optional[ParameterBounds] = None) -> "OptimizationParameters":
        """Generate random parameters within bounds."""
        bounds = bounds or ParameterBounds()
        
        cycle = random.randint(bounds.cycle_time_min, bounds.cycle_time_max)
        
        # Random green splits (must sum to 1.0)
        split1 = random.uniform(bounds.green_split_min, bounds.green_split_max)
        split2 = 1.0 - split1
        
        phases = [
            PhaseConfig("NS", split1),
            PhaseConfig("EW", split2),
        ]
        
        # Random lane configs
        approaches = []
        for direction in ["N", "S", "E", "W"]:
            lanes = random.randint(bounds.lanes_min, bounds.lanes_max)
            left = random.choice([True, False])
            right = random.choice([True, False])
            through = max(1, lanes - int(left) - int(right))
            
            approaches.append(ApproachConfig(
                direction, lanes, left, right, through
            ))
        
        ped_green = random.randint(bounds.ped_green_min, bounds.ped_green_max)
        
        return cls(
            cycle_time_sec=cycle,
            phases=phases,
            approaches=approaches,
            ped_green_sec=ped_green,
        )
    
    def encode(self) -> list[float]:
        """
        Encode parameters as float vector for GA operations.
        
        Returns:
            List of normalized float values [0, 1]
        """
        bounds = ParameterBounds()
        
        encoded = []
        
        # Cycle time (normalized)
        cycle_norm = (self.cycle_time_sec - bounds.cycle_time_min) / (
            bounds.cycle_time_max - bounds.cycle_time_min
        )
        encoded.append(cycle_norm)
        
        # Phase splits (already 0-1)
        for phase in self.phases:
            encoded.append(phase.green_split)
        
        # Lane counts (normalized)
        for approach in self.approaches:
            lane_norm = (approach.num_lanes - bounds.lanes_min) / (
                bounds.lanes_max - bounds.lanes_min
            )
            encoded.append(lane_norm)
            encoded.append(1.0 if approach.left_turn_lane else 0.0)
            encoded.append(1.0 if approach.right_turn_lane else 0.0)
        
        # Ped green (normalized)
        ped_norm = (self.ped_green_sec - bounds.ped_green_min) / (
            bounds.ped_green_max - bounds.ped_green_min
        )
        encoded.append(ped_norm)
        
        return encoded
    
    @classmethod
    def decode(cls, vector: list[float], bounds: Optional[ParameterBounds] = None) -> "OptimizationParameters":
        """
        Decode float vector back to parameters.
        
        Args:
            vector: Encoded parameter vector
            bounds: Parameter bounds
            
        Returns:
            OptimizationParameters instance
        """
        bounds = bounds or ParameterBounds()
        idx = 0
        
        # Cycle time
        cycle = int(
            vector[idx] * (bounds.cycle_time_max - bounds.cycle_time_min) +
            bounds.cycle_time_min
        )
        idx += 1
        
        # Phase splits (assume 2 phases)
        split1 = max(bounds.green_split_min, min(bounds.green_split_max, vector[idx]))
        split2 = 1.0 - split1
        idx += 1
        
        phases = [
            PhaseConfig("NS", split1),
            PhaseConfig("EW", split2),
        ]
        
        # Skip second phase in vector
        if idx < len(vector) and len(vector) > 10:
            idx += 1
        
        # Approaches (4 approaches, 3 values each)
        approaches = []
        for direction in ["N", "S", "E", "W"]:
            if idx + 2 < len(vector):
                lane_norm = vector[idx]
                lanes = int(
                    lane_norm * (bounds.lanes_max - bounds.lanes_min) +
                    bounds.lanes_min
                )
                left = vector[idx + 1] > 0.5
                right = vector[idx + 2] > 0.5
                through = max(1, lanes - int(left) - int(right))
                
                approaches.append(ApproachConfig(
                    direction, lanes, left, right, through
                ))
                idx += 3
            else:
                approaches.append(ApproachConfig(direction, 2))
        
        # Ped green
        if idx < len(vector):
            ped_green = int(
                vector[idx] * (bounds.ped_green_max - bounds.ped_green_min) +
                bounds.ped_green_min
            )
        else:
            ped_green = 20
        
        return cls(
            cycle_time_sec=cycle,
            phases=phases,
            approaches=approaches,
            ped_green_sec=ped_green,
        )
    
    def validate(self, bounds: Optional[ParameterBounds] = None) -> tuple[bool, list[str]]:
        """
        Validate parameters against bounds.
        
        Returns:
            Tuple of (is_valid, list of error messages)
        """
        bounds = bounds or ParameterBounds()
        errors = []
        
        # Check cycle time
        if not bounds.cycle_time_min <= self.cycle_time_sec <= bounds.cycle_time_max:
            errors.append(f"Cycle time {self.cycle_time_sec}s out of bounds")
        
        # Check phase splits sum to 1
        total_split = sum(p.green_split for p in self.phases)
        if abs(total_split - 1.0) > 0.01:
            errors.append(f"Phase splits sum to {total_split:.2f}, should be 1.0")
        
        # Check each phase split
        for phase in self.phases:
            if not bounds.green_split_min <= phase.green_split <= bounds.green_split_max:
                errors.append(f"Phase {phase.phase_id} split {phase.green_split:.2f} out of bounds")
        
        # Check lane counts
        for approach in self.approaches:
            if not bounds.lanes_min <= approach.num_lanes <= bounds.lanes_max:
                errors.append(f"Approach {approach.approach_id} lanes {approach.num_lanes} out of bounds")
        
        # Check ped green
        if not bounds.ped_green_min <= self.ped_green_sec <= bounds.ped_green_max:
            errors.append(f"Ped green {self.ped_green_sec}s out of bounds")
        
        return len(errors) == 0, errors
    
    def to_sumo_config(self) -> dict:
        """
        Convert to SUMO-compatible configuration.
        
        Returns:
            Dict with SUMO TLS and lane settings
        """
        tls_config = {
            "programID": "optimized",
            "offset": self.offset_sec,
            "phases": [],
        }
        
        for phase in self.phases:
            green_time = phase.get_green_time(self.cycle_time_sec)
            tls_config["phases"].append({
                "duration": green_time,
                "state": self._get_phase_state(phase.phase_id),
            })
            # Add yellow phase
            tls_config["phases"].append({
                "duration": phase.yellow_sec,
                "state": self._get_yellow_state(phase.phase_id),
            })
        
        lane_config = {}
        for approach in self.approaches:
            lane_config[approach.approach_id] = {
                "numLanes": approach.num_lanes,
                "leftTurn": approach.left_turn_lane,
                "rightTurn": approach.right_turn_lane,
                "through": approach.through_lanes,
            }
        
        return {
            "tls": tls_config,
            "lanes": lane_config,
        }
    
    def _get_phase_state(self, phase_id: str) -> str:
        """Get SUMO phase state string."""
        # Simplified 4-approach intersection
        if phase_id == "NS":
            return "GGGGrrrrGGGGrrrr"  # N-S green
        else:
            return "rrrrGGGGrrrrGGGG"  # E-W green
    
    def _get_yellow_state(self, phase_id: str) -> str:
        """Get SUMO yellow phase state."""
        if phase_id == "NS":
            return "yyyyrrrryyyyrrrr"
        else:
            return "rrrryyyyrrrryyyy"
