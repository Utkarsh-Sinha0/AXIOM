"""
AXIOM Urban V2.0 - IRC:106 Compliance Checker

Implements Indian Roads Congress Standard IRC:106 checks for At-Grade Intersections.
IRC:106 covers geometric design standards for intersections including:
- Lane widths
- Weaving lengths
- Corner radii
- Sight distances
- Median openings
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class IRC106Rule(str, Enum):
    """IRC:106 rule identifiers."""
    LANE_WIDTH = "IRC106_LANE_WIDTH"
    WEAVING_LENGTH = "IRC106_WEAVING_LENGTH"
    CORNER_RADIUS = "IRC106_CORNER_RADIUS"
    SIGHT_DISTANCE = "IRC106_SIGHT_DISTANCE"
    MEDIAN_WIDTH = "IRC106_MEDIAN_WIDTH"
    MEDIAN_OPENING = "IRC106_MEDIAN_OPENING"
    ISLAND_SIZE = "IRC106_ISLAND_SIZE"
    APPROACH_GRADIENT = "IRC106_APPROACH_GRADIENT"
    TURNING_LANE_LENGTH = "IRC106_TURNING_LANE_LENGTH"
    CHANNELIZATION = "IRC106_CHANNELIZATION"


class ViolationSeverity(str, Enum):
    """Severity levels for violations."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class CheckResult:
    """Result of a single compliance check."""
    
    rule: IRC106Rule
    passed: bool
    actual_value: float | str | None
    required_value: float | str
    message: str
    severity: ViolationSeverity = ViolationSeverity.MEDIUM
    remediation: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "rule": self.rule.value,
            "standard": "IRC:106",
            "passed": self.passed,
            "actual_value": self.actual_value,
            "required_value": self.required_value,
            "message": self.message,
            "severity": self.severity.value,
            "remediation": self.remediation,
            "context": self.context,
        }


class IRC106Checker:
    """
    IRC:106 At-Grade Intersection Compliance Checker.
    
    Implements geometric design checks as per Indian Roads Congress
    standard IRC:106 for at-grade intersections. These standards ensure
    safe and efficient traffic operations at intersections.
    
    Key checks:
    - Lane width minimums based on road classification
    - Weaving section length based on capacity
    - Corner radii for turning movements
    - Sight triangle requirements
    - Median and island dimensions
    
    Usage:
        checker = IRC106Checker()
        result = checker.check_lane_width(lane_width_m=3.5, highway_type="primary")
        if not result.passed:
            print(f"Violation: {result.message}")
    """
    
    # Lane width requirements by highway type (meters)
    LANE_WIDTH_MINIMUMS = {
        "motorway": 3.75,
        "trunk": 3.5,
        "primary": 3.5,
        "secondary": 3.25,
        "tertiary": 3.0,
        "residential": 2.75,
        "service": 2.5,
        "default": 3.0,
    }
    
    # Corner radii requirements by intersection type (meters)
    CORNER_RADII_MINIMUMS = {
        "arterial-arterial": 15.0,
        "arterial-collector": 12.0,
        "collector-collector": 10.0,
        "collector-local": 9.0,
        "local-local": 6.0,
        "default": 9.0,
    }
    
    # Weaving length requirements by capacity (meters)
    WEAVING_LENGTH_BY_CAPACITY = {
        1500: 75,   # < 1500 vph
        2000: 100,  # 1500-2000 vph
        2500: 125,  # 2000-2500 vph
        3000: 150,  # 2500-3000 vph
        3500: 175,  # 3000-3500 vph
        4000: 200,  # > 3500 vph
    }
    
    # Sight distance requirements by design speed (meters)
    SIGHT_DISTANCE_BY_SPEED = {
        30: 45,
        40: 70,
        50: 100,
        60: 130,
        70: 175,
        80: 220,
    }
    
    # Minimum island sizes (square meters)
    MINIMUM_ISLAND_AREA = 4.5  # 4.5 sq.m minimum for divisional islands
    
    def __init__(self):
        self.results: list[CheckResult] = []
    
    def clear_results(self) -> None:
        """Clear accumulated results."""
        self.results.clear()
    
    def get_all_results(self) -> list[CheckResult]:
        """Get all accumulated check results."""
        return self.results.copy()
    
    def check_lane_width(
        self,
        lane_width_m: float,
        highway_type: str = "default",
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if lane width meets IRC:106 requirements.
        
        IRC:106 specifies minimum lane widths based on road classification:
        - Arterials: 3.5m minimum
        - Collectors: 3.25m minimum
        - Local roads: 3.0m minimum
        
        Args:
            lane_width_m: Actual lane width in meters
            highway_type: Type of highway (primary, secondary, etc.)
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        min_width = self.LANE_WIDTH_MINIMUMS.get(
            highway_type.lower(),
            self.LANE_WIDTH_MINIMUMS["default"],
        )
        
        passed = lane_width_m >= min_width
        
        if passed:
            message = f"Lane width {lane_width_m}m meets {min_width}m minimum for {highway_type} roads"
        else:
            message = f"Lane width {lane_width_m}m is below {min_width}m minimum for {highway_type} roads"
        
        result = CheckResult(
            rule=IRC106Rule.LANE_WIDTH,
            passed=passed,
            actual_value=lane_width_m,
            required_value=min_width,
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation=f"Widen lane to at least {min_width}m" if not passed else "",
            context=context or {"highway_type": highway_type},
        )
        
        self.results.append(result)
        return result
    
    def check_weaving_length(
        self,
        length_m: float,
        capacity_vph: int,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if weaving section length meets IRC:106 requirements.
        
        IRC:106 specifies minimum weaving lengths based on traffic volume:
        - < 1500 vph: 75m minimum
        - 1500-3000 vph: 100-150m minimum
        - > 3000 vph: 175-200m minimum
        
        Args:
            length_m: Actual weaving section length in meters
            capacity_vph: Traffic capacity in vehicles per hour
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Find applicable minimum based on capacity
        min_length = 75  # Default for low capacity
        for cap_threshold, length_req in sorted(self.WEAVING_LENGTH_BY_CAPACITY.items()):
            if capacity_vph <= cap_threshold:
                min_length = length_req
                break
            min_length = length_req
        
        passed = length_m >= min_length
        
        if passed:
            message = f"Weaving length {length_m}m meets {min_length}m minimum for {capacity_vph} vph"
        else:
            message = f"Weaving length {length_m}m is below {min_length}m minimum for {capacity_vph} vph capacity"
        
        result = CheckResult(
            rule=IRC106Rule.WEAVING_LENGTH,
            passed=passed,
            actual_value=length_m,
            required_value=min_length,
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation=f"Extend weaving section to at least {min_length}m" if not passed else "",
            context=context or {"capacity_vph": capacity_vph},
        )
        
        self.results.append(result)
        return result
    
    def check_corner_radius(
        self,
        radius_m: float,
        intersection_type: str = "default",
        has_truck_turning: bool = False,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if corner radius meets IRC:106 requirements.
        
        IRC:106 specifies minimum corner radii based on intersection type
        and expected turning vehicles:
        - Arterial-Arterial: 15m minimum
        - Collector-Collector: 10m minimum
        - With truck turning: Add 3m
        
        Args:
            radius_m: Actual corner radius in meters
            intersection_type: Type of intersection
            has_truck_turning: Whether trucks make turns
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        min_radius = self.CORNER_RADII_MINIMUMS.get(
            intersection_type.lower(),
            self.CORNER_RADII_MINIMUMS["default"],
        )
        
        # Add extra for truck turning
        if has_truck_turning:
            min_radius += 3.0
        
        passed = radius_m >= min_radius
        
        truck_note = " (with truck accommodation)" if has_truck_turning else ""
        
        if passed:
            message = f"Corner radius {radius_m}m meets {min_radius}m minimum{truck_note}"
        else:
            message = f"Corner radius {radius_m}m is below {min_radius}m minimum{truck_note}"
        
        result = CheckResult(
            rule=IRC106Rule.CORNER_RADIUS,
            passed=passed,
            actual_value=radius_m,
            required_value=min_radius,
            message=message,
            severity=ViolationSeverity.MEDIUM if not passed else ViolationSeverity.LOW,
            remediation=f"Increase corner radius to at least {min_radius}m" if not passed else "",
            context=context or {
                "intersection_type": intersection_type,
                "has_truck_turning": has_truck_turning,
            },
        )
        
        self.results.append(result)
        return result
    
    def check_sight_distance(
        self,
        sight_distance_m: float,
        design_speed_kmh: int,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if intersection sight distance meets IRC:106 requirements.
        
        IRC:106 specifies minimum sight distances based on design speed:
        - 30 km/h: 45m minimum
        - 50 km/h: 100m minimum
        - 70 km/h: 175m minimum
        
        Args:
            sight_distance_m: Actual sight distance in meters
            design_speed_kmh: Design speed in km/h
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Find applicable minimum based on design speed
        min_distance = 45  # Default for 30 km/h
        for speed, dist in sorted(self.SIGHT_DISTANCE_BY_SPEED.items()):
            if design_speed_kmh <= speed:
                min_distance = dist
                break
            min_distance = dist
        
        passed = sight_distance_m >= min_distance
        
        if passed:
            message = f"Sight distance {sight_distance_m}m meets {min_distance}m minimum for {design_speed_kmh} km/h"
        else:
            message = f"Sight distance {sight_distance_m}m is below {min_distance}m minimum for {design_speed_kmh} km/h"
        
        result = CheckResult(
            rule=IRC106Rule.SIGHT_DISTANCE,
            passed=passed,
            actual_value=sight_distance_m,
            required_value=min_distance,
            message=message,
            severity=ViolationSeverity.CRITICAL if not passed else ViolationSeverity.LOW,
            remediation=f"Clear obstructions to achieve {min_distance}m sight distance" if not passed else "",
            context=context or {"design_speed_kmh": design_speed_kmh},
        )
        
        self.results.append(result)
        return result
    
    def check_median_width(
        self,
        median_width_m: float,
        road_type: str = "arterial",
        allows_u_turn: bool = False,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if median width meets IRC:106 requirements.
        
        IRC:106 specifies minimum median widths:
        - Standard: 1.2m minimum
        - With left turn lane: 3.0m minimum
        - With U-turn: 6.0m minimum
        
        Args:
            median_width_m: Actual median width in meters
            road_type: Type of road
            allows_u_turn: Whether U-turns are permitted
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        if allows_u_turn:
            min_width = 6.0
        elif road_type.lower() in ["arterial", "primary", "trunk"]:
            min_width = 3.0
        else:
            min_width = 1.2
        
        passed = median_width_m >= min_width
        
        u_turn_note = " (U-turn enabled)" if allows_u_turn else ""
        
        if passed:
            message = f"Median width {median_width_m}m meets {min_width}m minimum{u_turn_note}"
        else:
            message = f"Median width {median_width_m}m is below {min_width}m minimum{u_turn_note}"
        
        result = CheckResult(
            rule=IRC106Rule.MEDIAN_WIDTH,
            passed=passed,
            actual_value=median_width_m,
            required_value=min_width,
            message=message,
            severity=ViolationSeverity.MEDIUM if not passed else ViolationSeverity.LOW,
            remediation=f"Widen median to at least {min_width}m" if not passed else "",
            context=context or {
                "road_type": road_type,
                "allows_u_turn": allows_u_turn,
            },
        )
        
        self.results.append(result)
        return result
    
    def check_island_area(
        self,
        island_area_sqm: float,
        island_type: str = "divisional",
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if traffic island area meets IRC:106 requirements.
        
        IRC:106 specifies minimum island areas:
        - Divisional islands: 4.5 sq.m minimum
        - Channelizing islands: 7.0 sq.m minimum
        
        Args:
            island_area_sqm: Actual island area in square meters
            island_type: Type of island (divisional, channelizing)
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        if island_type.lower() == "channelizing":
            min_area = 7.0
        else:
            min_area = self.MINIMUM_ISLAND_AREA
        
        passed = island_area_sqm >= min_area
        
        if passed:
            message = f"Island area {island_area_sqm} sq.m meets {min_area} sq.m minimum"
        else:
            message = f"Island area {island_area_sqm} sq.m is below {min_area} sq.m minimum"
        
        result = CheckResult(
            rule=IRC106Rule.ISLAND_SIZE,
            passed=passed,
            actual_value=island_area_sqm,
            required_value=min_area,
            message=message,
            severity=ViolationSeverity.LOW if not passed else ViolationSeverity.LOW,
            remediation=f"Enlarge island to at least {min_area} sq.m" if not passed else "",
            context=context or {"island_type": island_type},
        )
        
        self.results.append(result)
        return result
    
    def check_turning_lane_length(
        self,
        lane_length_m: float,
        approach_speed_kmh: int,
        is_left_turn: bool = True,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if turning lane (deceleration/storage) length meets requirements.
        
        IRC:106 specifies turning lane lengths based on approach speed:
        - Deceleration length: f(approach speed)
        - Storage length: Based on queue analysis
        
        Args:
            lane_length_m: Actual turning lane length in meters
            approach_speed_kmh: Approach speed in km/h
            is_left_turn: Whether this is a left turn lane
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Simplified calculation: decel length = speed_kmh * 1.5
        decel_length = approach_speed_kmh * 1.5
        storage_length = 30  # Minimum 2-3 vehicles
        min_length = decel_length + storage_length
        
        passed = lane_length_m >= min_length
        
        turn_type = "left turn" if is_left_turn else "right turn"
        
        if passed:
            message = f"Turning lane {lane_length_m}m meets {min_length}m minimum for {turn_type}"
        else:
            message = f"Turning lane {lane_length_m}m is below {min_length}m minimum for {turn_type}"
        
        result = CheckResult(
            rule=IRC106Rule.TURNING_LANE_LENGTH,
            passed=passed,
            actual_value=lane_length_m,
            required_value=min_length,
            message=message,
            severity=ViolationSeverity.MEDIUM if not passed else ViolationSeverity.LOW,
            remediation=f"Extend turning lane to at least {min_length}m" if not passed else "",
            context=context or {
                "approach_speed_kmh": approach_speed_kmh,
                "is_left_turn": is_left_turn,
            },
        )
        
        self.results.append(result)
        return result
    
    def check_approach_gradient(
        self,
        gradient_percent: float,
        intersection_type: str = "signalized",
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if approach gradient meets IRC:106 requirements.
        
        IRC:106 specifies maximum approach gradients:
        - Signalized: 3% maximum
        - Unsignalized: 4% maximum
        
        Args:
            gradient_percent: Actual gradient in percent
            intersection_type: Type of intersection
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        max_gradient = 3.0 if intersection_type.lower() == "signalized" else 4.0
        
        passed = abs(gradient_percent) <= max_gradient
        
        if passed:
            message = f"Approach gradient {gradient_percent}% within {max_gradient}% maximum"
        else:
            message = f"Approach gradient {gradient_percent}% exceeds {max_gradient}% maximum"
        
        result = CheckResult(
            rule=IRC106Rule.APPROACH_GRADIENT,
            passed=passed,
            actual_value=gradient_percent,
            required_value=max_gradient,
            message=message,
            severity=ViolationSeverity.MEDIUM if not passed else ViolationSeverity.LOW,
            remediation=f"Re-grade approach to {max_gradient}% or less" if not passed else "",
            context=context or {"intersection_type": intersection_type},
        )
        
        self.results.append(result)
        return result
    
    def run_all_checks(
        self,
        junction_data: dict[str, Any],
    ) -> list[CheckResult]:
        """
        Run all applicable IRC:106 checks on junction data.
        
        Args:
            junction_data: Dictionary containing junction attributes
        
        Returns:
            List of all check results
        """
        self.clear_results()
        
        # Lane width check
        if "lane_width_m" in junction_data:
            self.check_lane_width(
                lane_width_m=junction_data["lane_width_m"],
                highway_type=junction_data.get("highway_type", "default"),
            )
        
        # Weaving length check
        if "weaving_length_m" in junction_data:
            self.check_weaving_length(
                length_m=junction_data["weaving_length_m"],
                capacity_vph=junction_data.get("capacity_vph", 2000),
            )
        
        # Corner radius check
        if "corner_radius_m" in junction_data:
            self.check_corner_radius(
                radius_m=junction_data["corner_radius_m"],
                intersection_type=junction_data.get("intersection_type", "default"),
                has_truck_turning=junction_data.get("has_truck_turning", False),
            )
        
        # Sight distance check
        if "sight_distance_m" in junction_data:
            self.check_sight_distance(
                sight_distance_m=junction_data["sight_distance_m"],
                design_speed_kmh=junction_data.get("design_speed_kmh", 50),
            )
        
        # Median width check
        if "median_width_m" in junction_data:
            self.check_median_width(
                median_width_m=junction_data["median_width_m"],
                road_type=junction_data.get("road_type", "arterial"),
                allows_u_turn=junction_data.get("allows_u_turn", False),
            )
        
        # Island area check
        if "island_area_sqm" in junction_data:
            self.check_island_area(
                island_area_sqm=junction_data["island_area_sqm"],
                island_type=junction_data.get("island_type", "divisional"),
            )
        
        # Turning lane length check
        if "turning_lane_length_m" in junction_data:
            self.check_turning_lane_length(
                lane_length_m=junction_data["turning_lane_length_m"],
                approach_speed_kmh=junction_data.get("approach_speed_kmh", 50),
                is_left_turn=junction_data.get("is_left_turn", True),
            )
        
        # Approach gradient check
        if "approach_gradient_pct" in junction_data:
            self.check_approach_gradient(
                gradient_percent=junction_data["approach_gradient_pct"],
                intersection_type=junction_data.get("intersection_type", "signalized"),
            )
        
        return self.get_all_results()
