"""
AXIOM Urban V3.0 - Junction Design Matcher

Sprint 6 Task S6-T4: Match road conditions to appropriate junction designs.
Design matching is jurisdiction-aware:
- India defaults to left-hand traffic (LHT)
- Rest-of-world defaults to right-hand traffic (RHT)
Callers should pass ``country`` and/or ``traffic_side`` when available.
"""

import json
import os
from dataclasses import dataclass
from typing import Optional

from app.infrastructure.database.models.corridors import Corridor, CorridorJunction
from app.models.junction_designs import (
    JunctionDesign,
    DesignMatch,
    DesignCategory,
    DesignSource,
    DesignLibrary,
    DesignCapacity,
    DesignDimensions,
    GeometryType,
    IRCCompliance,
    PedestrianFacility,
)
from app.application.services.indian_driving_rules import (
    INDIAN_ADAPTER,
    INDIAN_RULES,
    adapt_to_india,
)
from app.application.services.design_catalog import get_design_catalog


@dataclass
class MatchingConditions:
    """Conditions to match against designs."""
    
    # Traffic
    volume_vph: int = 1000
    peak_volume_vph: Optional[int] = None
    
    # Geometry
    approaches: int = 4
    speed_kph: int = 50
    
    # Pedestrian
    pedestrian_volume_pph: int = 100
    high_pedestrian_priority: bool = False
    
    # Constraints
    max_footprint_m: Optional[float] = None
    land_constrained: bool = False
    
    # Preferences
    prefer_irc_compliant: bool = True
    prefer_signalized: bool = False
    prefer_roundabout: bool = False
    
    # Safety
    accidents_per_year: int = 0
    is_black_spot: bool = False


@dataclass
class MatchWeights:
    """Weights for matching criteria."""
    
    volume: float = 0.25
    approaches: float = 0.20
    safety: float = 0.20
    pedestrian: float = 0.15
    footprint: float = 0.10
    compliance: float = 0.10


class JunctionMatcher:
    """
    Matches junction conditions to appropriate designs.
    
    Loads designs from JSON files and ranks by suitability.
    """
    
    def __init__(
        self,
        data_dir: Optional[str] = None,
        weights: Optional[MatchWeights] = None,
        country: Optional[str] = None,
        traffic_side: Optional[str] = None,
    ):
        """
        Initialize matcher.
        
        Args:
            data_dir: Path to data directory with design JSONs
            weights: Matching weights
        """
        self.data_dir = data_dir or self._default_data_dir()
        self.weights = weights or MatchWeights()

        self.country = (country or "India").strip() or "India"
        side = (traffic_side or "").strip().lower()
        if side not in {"left", "right"}:
            side = "left" if self.country.strip().lower() == "india" else "right"
        self.traffic_side = side
        self.library = self._load_designs()
    
    def _default_data_dir(self) -> str:
        """Get default data directory."""
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data",
        )
    
    def _load_designs(self) -> DesignLibrary:
        """Load designs from JSON files."""
        designs = []
        
        # Load IRC designs
        irc_path = os.path.join(self.data_dir, "irc_junction_designs.json")
        if os.path.exists(irc_path):
            with open(irc_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for design_data in data.get("designs", []):
                    try:
                        designs.append(self._parse_design(design_data))
                    except Exception:
                        pass  # Skip invalid designs
        
        # Load international designs
        intl_path = os.path.join(self.data_dir, "international_junction_designs.json")
        if os.path.exists(intl_path):
            with open(intl_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for design_data in data.get("designs", []):
                    try:
                        designs.append(self._parse_design(design_data))
                    except Exception:
                        pass

        # Additive fallback: load the curated design catalog so the library is never empty.
        # This catalog intentionally stores only "family" metadata; we map it into JunctionDesign
        # objects to power matching + reporting.
        try:
            catalog = get_design_catalog().list_designs(
                country=self.country,
                traffic_side=self.traffic_side,
                include_references=False,
            )
            for raw in catalog.get("designs", []) or []:
                if not isinstance(raw, dict):
                    continue
                design_id = str(raw.get("design_family_id") or "").strip()
                display_name = str(raw.get("display_name") or "").strip()
                group = str(raw.get("group") or "").strip().lower()
                summary = str(raw.get("summary") or "").strip()
                if not design_id or not display_name:
                    continue

                if group == "signalized":
                    category = DesignCategory.SIGNALIZED
                elif group == "roundabout":
                    category = DesignCategory.ROUNDABOUT
                elif group == "grade_separated":
                    category = DesignCategory.GRADE_SEPARATED
                elif group == "channelized":
                    category = DesignCategory.CHANNELIZED
                else:
                    category = DesignCategory.UNSIGNALIZED

                legacy = str(raw.get("legacy_junction_type") or "").strip().lower()
                if "roundabout" in design_id:
                    geometry = GeometryType.ROUNDABOUT
                elif "cloverleaf" in design_id:
                    geometry = GeometryType.CLOVERLEAF
                elif legacy == "t":
                    geometry = GeometryType.T
                elif legacy == "staggered":
                    geometry = GeometryType.STAGGERED
                elif "flyover" in design_id:
                    geometry = GeometryType.FLYOVER
                else:
                    geometry = GeometryType.CROSS

                designs.append(
                    JunctionDesign(
                        id=design_id,
                        name=display_name,
                        category=category,
                        source=DesignSource.HCM,
                        description=summary or "",
                        use_case=summary or "",
                        geometry_type=geometry,
                        approaches=4,
                        metadata={
                            "support_level": raw.get("support_level"),
                            "support_tier": raw.get("support_tier"),
                            "driving_sides": raw.get("driving_sides"),
                            "legacy_junction_type": raw.get("legacy_junction_type"),
                            "effective_country": raw.get("effective_country"),
                            "effective_traffic_side": raw.get("effective_traffic_side"),
                        },
                    )
                )
        except Exception:
            pass
        
        return DesignLibrary(designs=designs)
    
    def _parse_design(self, data: dict) -> JunctionDesign:
        """Parse design from JSON dict."""
        capacity = None
        if data.get("capacity"):
            capacity = DesignCapacity(**data["capacity"])

        dimensions = None
        if data.get("dimensions"):
            dimensions = DesignDimensions(**data["dimensions"])

        irc_compliance = None
        if data.get("irc_compliance"):
            irc_compliance = IRCCompliance(**data["irc_compliance"])

        pedestrian_facilities = []
        if data.get("pedestrian_facilities"):
            pedestrian_facilities = [
                PedestrianFacility(**item) for item in data["pedestrian_facilities"]
            ]
        elif data.get("pedestrian"):
            pedestrian_facilities = [PedestrianFacility(**data["pedestrian"])]

        geometry_value = data.get("geometry_type", "cross")
        try:
            geometry_type = GeometryType(geometry_value)
        except ValueError:
            geometry_type = GeometryType.CROSS

        return JunctionDesign(
            id=data["id"],
            name=data["name"],
            category=DesignCategory(data["category"]),
            source=DesignSource(data["source"]),
            description=data.get("description", ""),
            use_case=data.get("use_case", ""),
            geometry_type=geometry_type,
            approaches=data.get("approaches", 4),
            capacity=capacity,
            dimensions=dimensions,
            irc_compliance=irc_compliance,
            pedestrian_facilities=pedestrian_facilities,
            metadata=data.get("metadata", {}),
        )
    
    def find_matches(
        self,
        conditions: MatchingConditions,
        top_n: int = 5,
    ) -> list[DesignMatch]:
        """
        Find matching designs for given conditions.
        
        Args:
            conditions: Junction conditions to match
            top_n: Number of top matches to return
            
        Returns:
            List of DesignMatch sorted by score
        """
        matches = []
        
        for design in self.library.designs:
            score, reasons, modifications = self._calculate_match(design, conditions)
            
            if score > 0.1:  # Minimum threshold
                matches.append(DesignMatch(
                    design=design,
                    match_score=score,
                    match_reasons=reasons,
                    modifications_needed=modifications,
                ))
        
        # Sort by score descending
        matches.sort(key=lambda m: m.match_score, reverse=True)
        
        return matches[:top_n]
    
    def _calculate_match(
        self,
        design: JunctionDesign,
        conditions: MatchingConditions,
    ) -> tuple[float, list[str], list[str]]:
        """
        Calculate match score for a design.
        
        Returns:
            Tuple of (score, match_reasons, modifications_needed)
        """
        score = 0.0
        reasons = []
        modifications = []
        
        # Volume match
        volume_score = self._score_volume(design, conditions)
        score += volume_score * self.weights.volume
        if volume_score > 0.7:
            reasons.append(f"Volume {conditions.volume_vph} vph is within design range")
        elif volume_score < 0.3:
            modifications.append("Consider capacity upgrades for peak volumes")
        
        # Approaches match
        if design.approaches == conditions.approaches:
            score += 1.0 * self.weights.approaches
            reasons.append(f"Design supports {conditions.approaches} approaches")
        elif abs(design.approaches - conditions.approaches) == 1:
            score += 0.5 * self.weights.approaches
            modifications.append(f"Adapt from {design.approaches} to {conditions.approaches} arms")
        
        # Safety consideration
        safety_score = self._score_safety(design, conditions)
        score += safety_score * self.weights.safety
        if conditions.is_black_spot and safety_score > 0.7:
            reasons.append("Design addresses safety concerns")
        
        # Pedestrian match
        ped_score = self._score_pedestrian(design, conditions)
        score += ped_score * self.weights.pedestrian
        if conditions.high_pedestrian_priority and ped_score > 0.7:
            reasons.append("Includes pedestrian facilities")
        elif conditions.high_pedestrian_priority and ped_score < 0.5:
            modifications.append("Add pedestrian crossing facilities")
        
        # Footprint constraint
        footprint_score = self._score_footprint(design, conditions)
        score += footprint_score * self.weights.footprint
        if conditions.land_constrained and footprint_score < 0.5:
            modifications.append("Consider compact variant or alternative design")
        
        # Local compliance preference (IRC in India, informational elsewhere)
        if conditions.prefer_irc_compliant and design.is_irc_compliant:
            score += 1.0 * self.weights.compliance
            reasons.append(f"IRC compliant ({design.source.value})")
            if self.traffic_side == "left":
                reasons.append("Driving side: left-hand traffic (LHT)")
            else:
                reasons.append("Driving side: right-hand traffic (RHT)")
        elif conditions.prefer_irc_compliant and not design.is_irc_compliant:
            modifications.append("Verify local code compliance")
            # Adaptation note for non-native driving-side designs.
            modifications.append(f"Adapt to {('left-hand' if self.traffic_side == 'left' else 'right-hand')} traffic conventions")
            if design.source == DesignSource.MUTCD and self.traffic_side == "left":
                # MUTCD guidance is typically phrased for RHT; highlight the needed swap in LHT.
                modifications.append("Convert from RHT conventions: swap left/right turn lanes and priorities")
            if design.category in [DesignCategory.ROUNDABOUT, DesignCategory.MINI_ROUNDABOUT]:
                modifications.append(
                    "Configure circulation direction: "
                    + ("clockwise (LHT)" if self.traffic_side == "left" else "counter-clockwise (RHT)")
                )
            elif design.source == DesignSource.DMRB:
                if self.traffic_side == "left":
                    reasons.append("UK/DMRB design family aligns with LHT conventions")
                else:
                    modifications.append("Convert from LHT conventions to RHT conventions (swap circulation/turn priorities)")
        
        # Category preferences
        if conditions.prefer_signalized and design.is_signalized:
            score += 0.1
            reasons.append("Signalized as preferred")
        
        if conditions.prefer_roundabout and design.category == DesignCategory.ROUNDABOUT:
            score += 0.1
            reasons.append("Roundabout as preferred")
        
        # Normalize score
        score = min(1.0, score)
        
        return score, reasons, modifications
    
    def _score_volume(self, design: JunctionDesign, conditions: MatchingConditions) -> float:
        """Score volume match."""
        if design.capacity is None:
            return 0.7
        volume = conditions.volume_vph
        min_v = design.capacity.min_volume_vph
        max_v = design.capacity.max_volume_vph
        opt_v = design.capacity.optimal_volume_vph
        
        if min_v <= volume <= max_v:
            # Within range - score by distance from optimal
            if volume <= opt_v:
                return 0.7 + 0.3 * (volume - min_v) / max(1, opt_v - min_v)
            else:
                return 0.7 + 0.3 * (max_v - volume) / max(1, max_v - opt_v)
        elif volume < min_v:
            # Under capacity - may be acceptable
            ratio = volume / min_v
            return max(0, ratio - 0.2)
        else:
            # Over capacity - poor match
            ratio = max_v / volume
            return max(0, ratio - 0.3)
    
    def _score_safety(self, design: JunctionDesign, conditions: MatchingConditions) -> float:
        """Score safety improvement potential."""
        if not conditions.is_black_spot:
            return 0.5  # Neutral
        
        # Roundabouts are generally safer
        if design.category in [DesignCategory.ROUNDABOUT, DesignCategory.MINI_ROUNDABOUT]:
            return 1.0
        
        # Grade-separated eliminates conflicts
        if design.category == DesignCategory.GRADE_SEPARATED:
            return 0.95
        
        # Signalized provides control
        if design.is_signalized:
            return 0.8
        
        # Channelized reduces conflicts
        if design.category == DesignCategory.CHANNELIZED:
            return 0.7
        
        return 0.4
    
    def _score_pedestrian(self, design: JunctionDesign, conditions: MatchingConditions) -> float:
        """Score pedestrian facility match."""
        if not conditions.high_pedestrian_priority:
            return 0.7  # Don't penalize

        facilities = getattr(design, "pedestrian_facilities", [])
        if facilities:
            if any(f.has_crosswalk for f in facilities):
                return 0.8
        
        # Some designs inherently support pedestrians
        if design.is_signalized:
            return 0.6
        
        return 0.3
    
    def _score_footprint(self, design: JunctionDesign, conditions: MatchingConditions) -> float:
        """Score footprint constraint."""
        if not conditions.max_footprint_m or not design.dimensions:
            return 0.7  # Unknown

        width = getattr(design.dimensions, "footprint_width_m", None)
        length = getattr(design.dimensions, "footprint_length_m", None)
        if width is None:
            width = getattr(design.dimensions, "max_width_m", None)
        if length is None and getattr(design.dimensions, "max_radius_m", None):
            length = design.dimensions.max_radius_m * 2
        if width is None and length is None:
            return 0.7

        design_footprint = max(v for v in [width, length] if v is not None)
        
        if design_footprint <= conditions.max_footprint_m:
            return 1.0
        
        # Penalty for exceeding
        ratio = conditions.max_footprint_m / design_footprint
        return max(0, ratio)
    
    def get_design_by_id(self, design_id: str) -> Optional[JunctionDesign]:
        """Get a specific design by ID."""
        return self.library.get_by_id(design_id)
    
    def get_designs_by_category(self, category: DesignCategory) -> list[JunctionDesign]:
        """Get all designs in a category."""
        return self.library.get_by_category(category)
    
    def get_irc_designs(self) -> list[JunctionDesign]:
        """Get all IRC-compliant designs."""
        return self.library.get_irc_compliant()
    
    def get_sumo_india_config(self) -> dict:
        """
        Get SUMO configuration for Indian left-hand traffic simulation.
        
        Returns:
            Dict with SUMO settings for LHT simulation
        """
        return INDIAN_ADAPTER.get_sumo_lht_config()
    
    def adapt_design_for_india(self, design_dict: dict) -> dict:
        """
        Adapt a design dictionary to Indian driving rules.
        
        Args:
            design_dict: Raw design data
            
        Returns:
            Adapted design with Indian LHT conventions
        """
        return adapt_to_india(design_dict)
    
    def validate_for_india(self, design_dict: dict) -> tuple[bool, list[str]]:
        """
        Validate a design for Indian deployment.
        
        Args:
            design_dict: Design dictionary to validate
            
        Returns:
            Tuple of (is_valid, list of issues)
        """
        return INDIAN_ADAPTER.validate_for_india(design_dict)

