"""
AXIOM Urban V3.0 - Junction Design Models

Models for junction design library and matching.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class DesignCategory(Enum):
    """Category of junction design."""
    SIGNALIZED = "signalized"
    UNSIGNALIZED = "unsignalized"
    ROUNDABOUT = "roundabout"
    GRADE_SEPARATED = "grade_separated"
    MINI_ROUNDABOUT = "mini_roundabout"
    CHANNELIZED = "channelized"


class DesignSource(Enum):
    """Source/standard for the design."""
    IRC_106 = "IRC:106"
    IRC_119 = "IRC:119"
    IRC_92 = "IRC:92"
    IRC_35 = "IRC:35"
    MUTCD = "MUTCD"
    DMRB = "DMRB"
    NACTO = "NACTO"
    HCM = "HCM"


class GeometryType(Enum):
    """Geometric configuration of the junction."""
    CROSS = "cross"
    T = "t"
    Y = "y"
    ROUNDABOUT = "roundabout"
    STAGGERED = "staggered"
    SKEWED = "skewed"
    FLYOVER = "flyover"
    CLOVERLEAF = "cloverleaf"


class ComplianceLevel(Enum):
    """Level of IRC compliance."""
    FULL = "full"
    PARTIAL = "partial"
    NONE = "none"


@dataclass
class IRCCompliance:
    """IRC compliance information."""
    irc_code: str
    clause_ref: str
    compliance_level: ComplianceLevel
    notes: Optional[str] = None


@dataclass
class DesignCapacity:
    """Capacity parameters for a design."""
    min_volume_vph: int = 500
    max_volume_vph: int = 5000
    optimal_volume_vph: int = 2000
    saturation_flow: Optional[int] = None


@dataclass
class DesignDimensions:
    """Physical dimensions of a design."""
    min_width_m: float = 3.5
    max_width_m: float = 15.0
    min_radius_m: Optional[float] = None
    max_radius_m: Optional[float] = None


@dataclass
class LaneConfiguration:
    """Lane configuration for an approach."""
    approach_id: str
    total_lanes: int
    left_turn_lanes: int = 0
    through_lanes: int = 1
    right_turn_lanes: int = 0
    
    def validate_lanes(self) -> bool:
        """Check if lane counts add up."""
        return (self.left_turn_lanes + self.through_lanes + self.right_turn_lanes) <= self.total_lanes


@dataclass
class SignalPhase:
    """Traffic signal phase configuration."""
    phase_id: int
    movements: list[str] = field(default_factory=list)
    min_green_sec: int = 10
    max_green_sec: int = 60
    yellow_sec: int = 3
    all_red_sec: int = 2


@dataclass
class PedestrianFacility:
    """Pedestrian facility configuration."""
    has_crosswalk: bool = True
    has_refuge_island: bool = False
    has_tactile_paving: bool = False
    crossing_width_m: float = 3.0
    crossing_time_sec: Optional[int] = None


@dataclass
class JunctionDesign:
    """A junction design template."""
    id: str
    name: str
    category: DesignCategory
    source: DesignSource
    description: str
    use_case: str
    geometry_type: GeometryType
    approaches: int = 4
    capacity: Optional[DesignCapacity] = None
    dimensions: Optional[DesignDimensions] = None
    irc_compliance: Optional[IRCCompliance] = None
    lane_configs: list[LaneConfiguration] = field(default_factory=list)
    signal_phases: list[SignalPhase] = field(default_factory=list)
    pedestrian_facilities: list[PedestrianFacility] = field(default_factory=list)
    svg_template: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    
    @property
    def is_irc_compliant(self) -> bool:
        """Check if design is IRC compliant."""
        if self.irc_compliance is None:
            return False
        return self.irc_compliance.compliance_level in (ComplianceLevel.FULL, ComplianceLevel.PARTIAL)
    
    @property
    def is_signalized(self) -> bool:
        """Check if design is signalized."""
        return self.category == DesignCategory.SIGNALIZED
    
    def matches_volume(self, volume_vph: int) -> bool:
        """Check if volume is in acceptable range."""
        if self.capacity is None:
            return True
        return self.capacity.min_volume_vph <= volume_vph <= self.capacity.max_volume_vph
    
    def matches_approaches(self, num_approaches: int) -> bool:
        """Check if approach count matches."""
        return self.approaches == num_approaches
    
    def to_summary_dict(self) -> dict[str, Any]:
        """Convert to summary dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value,
            "source": self.source.value,
            "is_irc_compliant": self.is_irc_compliant,
            "is_signalized": self.is_signalized,
            "approaches": self.approaches,
        }


@dataclass
class DesignMatch:
    """Result of matching a junction to a design."""
    design: JunctionDesign
    match_score: float
    match_reasons: list[str] = field(default_factory=list)
    modifications_needed: list[str] = field(default_factory=list)
    estimated_cost: Optional[float] = None
    
    @property
    def is_direct_match(self) -> bool:
        """Check if this is a direct match (no modifications needed)."""
        return self.match_score >= 0.9 and len(self.modifications_needed) == 0


@dataclass
class DesignLibrary:
    """Collection of junction designs."""
    designs: list[JunctionDesign] = field(default_factory=list)
    
    def get_by_id(self, design_id: str) -> Optional[JunctionDesign]:
        """Get design by ID."""
        for design in self.designs:
            if design.id == design_id:
                return design
        return None
    
    def get_by_category(self, category: DesignCategory) -> list[JunctionDesign]:
        """Get all designs in a category."""
        return [d for d in self.designs if d.category == category]
    
    def get_irc_compliant(self) -> list[JunctionDesign]:
        """Get all IRC compliant designs."""
        return [d for d in self.designs if d.is_irc_compliant]
    
    def find_matches(
        self,
        volume_vph: int,
        num_approaches: int,
        require_irc: bool = False,
    ) -> list[DesignMatch]:
        """Find matching designs for given parameters."""
        matches = []
        
        for design in self.designs:
            if require_irc and not design.is_irc_compliant:
                continue
            
            score = 0.0
            reasons = []
            modifications = []
            
            # Volume match
            if design.matches_volume(volume_vph):
                score += 0.4
                reasons.append("Volume in range")
            else:
                modifications.append("Requires capacity adjustment")
            
            # Approach match
            if design.matches_approaches(num_approaches):
                score += 0.3
                reasons.append("Approach count matches")
            else:
                modifications.append(f"Designed for {design.approaches} approaches")
            
            # IRC compliance bonus
            if design.is_irc_compliant:
                score += 0.2
                reasons.append("IRC compliant")
            
            # Category completeness
            score += 0.1
            
            if score > 0.3:
                matches.append(DesignMatch(
                    design=design,
                    match_score=min(score, 1.0),
                    match_reasons=reasons,
                    modifications_needed=modifications,
                ))
        
        return sorted(matches, key=lambda m: m.match_score, reverse=True)
