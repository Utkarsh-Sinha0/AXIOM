"""
AXIOM Urban V2.0 - IRC:119 Compliance Checker

Implements Indian Roads Congress Standard IRC:119 checks for Traffic Signal Design.
IRC:119 covers signal timing standards including:
- Cycle times
- Minimum green times
- Yellow (amber) intervals
- All-red clearance intervals
- Pedestrian timing
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class IRC119Rule(str, Enum):
    """IRC:119 rule identifiers."""
    CYCLE_TIME = "IRC119_CYCLE_TIME"
    MINIMUM_GREEN = "IRC119_MINIMUM_GREEN"
    MAXIMUM_GREEN = "IRC119_MAXIMUM_GREEN"
    YELLOW_INTERVAL = "IRC119_YELLOW_INTERVAL"
    ALL_RED_CLEARANCE = "IRC119_ALL_RED_CLEARANCE"
    PEDESTRIAN_WALK = "IRC119_PEDESTRIAN_WALK"
    PEDESTRIAN_CLEARANCE = "IRC119_PEDESTRIAN_CLEARANCE"
    PHASE_SEQUENCE = "IRC119_PHASE_SEQUENCE"
    LEFT_TURN_PHASE = "IRC119_LEFT_TURN_PHASE"
    STARTUP_LOST_TIME = "IRC119_STARTUP_LOST_TIME"


class ViolationSeverity(str, Enum):
    """Severity levels for violations."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class CheckResult:
    """Result of a single compliance check."""
    
    rule: IRC119Rule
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
            "standard": "IRC:119",
            "passed": self.passed,
            "actual_value": self.actual_value,
            "required_value": self.required_value,
            "message": self.message,
            "severity": self.severity.value,
            "remediation": self.remediation,
            "context": self.context,
        }


class IRC119Checker:
    """
    IRC:119 Traffic Signal Design Compliance Checker.
    
    Implements signal timing checks as per Indian Roads Congress
    standard IRC:119 for traffic signal design. These standards ensure
    safe and efficient signal operations.
    
    Key checks:
    - Cycle time within 60-120 seconds
    - Minimum green time based on approach speed
    - Yellow/amber interval based on approach speed
    - All-red clearance based on intersection width
    - Pedestrian timing requirements
    
    Usage:
        checker = IRC119Checker()
        result = checker.check_cycle_time(cycle_time_sec=90)
        if not result.passed:
            print(f"Violation: {result.message}")
    """
    
    # Cycle time limits
    MIN_CYCLE_TIME_SEC = 60
    MAX_CYCLE_TIME_SEC = 120
    OPTIMAL_CYCLE_TIME_SEC = 90
    
    # Minimum green time by approach speed (seconds)
    MIN_GREEN_BY_SPEED = {
        30: 10,
        40: 12,
        50: 15,
        60: 18,
        70: 20,
        80: 25,
    }
    
    # Maximum green time (to prevent excessive delay)
    MAX_GREEN_TIME_SEC = 60
    
    # Yellow interval by approach speed (seconds)
    YELLOW_BY_SPEED = {
        30: 3,
        40: 3,
        50: 4,
        60: 4,
        70: 5,
        80: 5,
    }
    
    # All-red clearance time calculation
    # Based on: intersection_width / clearance_speed + reaction_time
    CLEARANCE_SPEED_MPS = 8.0  # 8 m/s = ~30 km/h
    REACTION_TIME_SEC = 1.0
    MIN_ALL_RED_SEC = 2
    MAX_ALL_RED_SEC = 6
    
    # Pedestrian timing requirements
    MIN_WALK_TIME_SEC = 7
    PEDESTRIAN_SPEED_MPS = 1.2  # Walking speed
    
    def __init__(self):
        self.results: list[CheckResult] = []
    
    def clear_results(self) -> None:
        """Clear accumulated results."""
        self.results.clear()
    
    def get_all_results(self) -> list[CheckResult]:
        """Get all accumulated check results."""
        return self.results.copy()
    
    def check_cycle_time(
        self,
        cycle_time_sec: int,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if cycle time meets IRC:119 requirements.
        
        IRC:119 specifies cycle time should be between 60-120 seconds
        for optimal signal efficiency. Below 60s reduces green time
        effectiveness; above 120s causes excessive delay.
        
        Args:
            cycle_time_sec: Total cycle time in seconds
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        passed = self.MIN_CYCLE_TIME_SEC <= cycle_time_sec <= self.MAX_CYCLE_TIME_SEC
        
        if passed:
            message = f"Cycle time {cycle_time_sec}s is within {self.MIN_CYCLE_TIME_SEC}-{self.MAX_CYCLE_TIME_SEC}s range"
            severity = ViolationSeverity.LOW
        elif cycle_time_sec < self.MIN_CYCLE_TIME_SEC:
            message = f"Cycle time {cycle_time_sec}s is below {self.MIN_CYCLE_TIME_SEC}s minimum"
            severity = ViolationSeverity.MEDIUM
        else:
            message = f"Cycle time {cycle_time_sec}s exceeds {self.MAX_CYCLE_TIME_SEC}s maximum"
            severity = ViolationSeverity.MEDIUM
        
        result = CheckResult(
            rule=IRC119Rule.CYCLE_TIME,
            passed=passed,
            actual_value=cycle_time_sec,
            required_value=f"{self.MIN_CYCLE_TIME_SEC}-{self.MAX_CYCLE_TIME_SEC}s",
            message=message,
            severity=severity,
            remediation=f"Adjust cycle time to {self.OPTIMAL_CYCLE_TIME_SEC}s" if not passed else "",
            context=context or {},
        )
        
        self.results.append(result)
        return result
    
    def check_minimum_green(
        self,
        green_time_sec: int,
        approach_speed_kmh: int = 50,
        phase_name: str = "Phase",
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if green time meets minimum requirements.
        
        IRC:119 specifies minimum green times based on approach speed:
        - 30 km/h: 10s minimum
        - 50 km/h: 15s minimum
        - 70 km/h: 20s minimum
        
        These minimums ensure safe vehicle acceleration and pedestrian crossing.
        
        Args:
            green_time_sec: Actual green time in seconds
            approach_speed_kmh: Approach speed in km/h
            phase_name: Name of the phase for context
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Find applicable minimum based on speed
        min_green = 10  # Default
        for speed, green_req in sorted(self.MIN_GREEN_BY_SPEED.items()):
            if approach_speed_kmh <= speed:
                min_green = green_req
                break
            min_green = green_req
        
        passed = green_time_sec >= min_green
        
        if passed:
            message = f"{phase_name}: Green time {green_time_sec}s meets {min_green}s minimum"
        else:
            message = f"{phase_name}: Green time {green_time_sec}s is below {min_green}s minimum for {approach_speed_kmh} km/h"
        
        result = CheckResult(
            rule=IRC119Rule.MINIMUM_GREEN,
            passed=passed,
            actual_value=green_time_sec,
            required_value=min_green,
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation=f"Increase {phase_name} green time to at least {min_green}s" if not passed else "",
            context=context or {
                "phase_name": phase_name,
                "approach_speed_kmh": approach_speed_kmh,
            },
        )
        
        self.results.append(result)
        return result
    
    def check_maximum_green(
        self,
        green_time_sec: int,
        phase_name: str = "Phase",
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if green time is within maximum limits.
        
        IRC:119 recommends maximum green time of 60s to prevent
        excessive delay to cross traffic and pedestrians.
        
        Args:
            green_time_sec: Actual green time in seconds
            phase_name: Name of the phase for context
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        passed = green_time_sec <= self.MAX_GREEN_TIME_SEC
        
        if passed:
            message = f"{phase_name}: Green time {green_time_sec}s is within {self.MAX_GREEN_TIME_SEC}s maximum"
        else:
            message = f"{phase_name}: Green time {green_time_sec}s exceeds {self.MAX_GREEN_TIME_SEC}s maximum"
        
        result = CheckResult(
            rule=IRC119Rule.MAXIMUM_GREEN,
            passed=passed,
            actual_value=green_time_sec,
            required_value=self.MAX_GREEN_TIME_SEC,
            message=message,
            severity=ViolationSeverity.MEDIUM if not passed else ViolationSeverity.LOW,
            remediation=f"Reduce {phase_name} green time or split into multiple phases" if not passed else "",
            context=context or {"phase_name": phase_name},
        )
        
        self.results.append(result)
        return result
    
    def check_yellow_interval(
        self,
        yellow_time_sec: float,
        approach_speed_kmh: int = 50,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if yellow (amber) interval meets requirements.
        
        IRC:119 specifies yellow intervals based on approach speed:
        - ≤40 km/h: 3s minimum
        - 50-60 km/h: 4s minimum
        - ≥70 km/h: 5s minimum
        
        Args:
            yellow_time_sec: Yellow interval in seconds
            approach_speed_kmh: Approach speed in km/h
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Find required yellow time
        required_yellow = 3  # Default
        for speed, yellow_req in sorted(self.YELLOW_BY_SPEED.items()):
            if approach_speed_kmh <= speed:
                required_yellow = yellow_req
                break
            required_yellow = yellow_req
        
        passed = yellow_time_sec >= required_yellow
        
        if passed:
            message = f"Yellow interval {yellow_time_sec}s meets {required_yellow}s minimum"
        else:
            message = f"Yellow interval {yellow_time_sec}s is below {required_yellow}s minimum for {approach_speed_kmh} km/h"
        
        result = CheckResult(
            rule=IRC119Rule.YELLOW_INTERVAL,
            passed=passed,
            actual_value=yellow_time_sec,
            required_value=required_yellow,
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation=f"Increase yellow interval to {required_yellow}s" if not passed else "",
            context=context or {"approach_speed_kmh": approach_speed_kmh},
        )
        
        self.results.append(result)
        return result
    
    def check_all_red_clearance(
        self,
        all_red_sec: float,
        intersection_width_m: float,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if all-red clearance interval meets requirements.
        
        IRC:119 specifies all-red clearance based on intersection width:
        All-red = (intersection_width / clearance_speed) + reaction_time
        
        Minimum 2s, maximum 6s.
        
        Args:
            all_red_sec: All-red clearance time in seconds
            intersection_width_m: Width of intersection in meters
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Calculate required all-red
        calculated_all_red = (intersection_width_m / self.CLEARANCE_SPEED_MPS) + self.REACTION_TIME_SEC
        required_all_red = max(
            self.MIN_ALL_RED_SEC,
            min(self.MAX_ALL_RED_SEC, round(calculated_all_red))
        )
        
        passed = all_red_sec >= required_all_red
        
        if passed:
            message = f"All-red clearance {all_red_sec}s meets {required_all_red}s requirement for {intersection_width_m}m width"
        else:
            message = f"All-red clearance {all_red_sec}s is below {required_all_red}s requirement for {intersection_width_m}m intersection"
        
        result = CheckResult(
            rule=IRC119Rule.ALL_RED_CLEARANCE,
            passed=passed,
            actual_value=all_red_sec,
            required_value=required_all_red,
            message=message,
            severity=ViolationSeverity.CRITICAL if not passed else ViolationSeverity.LOW,
            remediation=f"Increase all-red clearance to {required_all_red}s" if not passed else "",
            context=context or {"intersection_width_m": intersection_width_m},
        )
        
        self.results.append(result)
        return result
    
    def check_pedestrian_walk_time(
        self,
        walk_time_sec: float,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if pedestrian WALK time meets requirements.
        
        IRC:119 specifies minimum 7s WALK time to allow
        pedestrians to start crossing.
        
        Args:
            walk_time_sec: WALK signal duration in seconds
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        passed = walk_time_sec >= self.MIN_WALK_TIME_SEC
        
        if passed:
            message = f"Pedestrian WALK time {walk_time_sec}s meets {self.MIN_WALK_TIME_SEC}s minimum"
        else:
            message = f"Pedestrian WALK time {walk_time_sec}s is below {self.MIN_WALK_TIME_SEC}s minimum"
        
        result = CheckResult(
            rule=IRC119Rule.PEDESTRIAN_WALK,
            passed=passed,
            actual_value=walk_time_sec,
            required_value=self.MIN_WALK_TIME_SEC,
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation=f"Increase WALK time to at least {self.MIN_WALK_TIME_SEC}s" if not passed else "",
            context=context or {},
        )
        
        self.results.append(result)
        return result
    
    def check_pedestrian_clearance(
        self,
        clearance_time_sec: float,
        crossing_distance_m: float,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if pedestrian clearance time meets requirements.
        
        IRC:119 specifies clearance time based on crossing distance:
        Clearance = crossing_distance / walking_speed (1.2 m/s)
        
        Args:
            clearance_time_sec: Pedestrian clearance time in seconds
            crossing_distance_m: Crossing distance in meters
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        required_clearance = round(crossing_distance_m / self.PEDESTRIAN_SPEED_MPS)
        
        passed = clearance_time_sec >= required_clearance
        
        if passed:
            message = f"Pedestrian clearance {clearance_time_sec}s meets {required_clearance}s for {crossing_distance_m}m crossing"
        else:
            message = f"Pedestrian clearance {clearance_time_sec}s is below {required_clearance}s for {crossing_distance_m}m crossing"
        
        result = CheckResult(
            rule=IRC119Rule.PEDESTRIAN_CLEARANCE,
            passed=passed,
            actual_value=clearance_time_sec,
            required_value=required_clearance,
            message=message,
            severity=ViolationSeverity.CRITICAL if not passed else ViolationSeverity.LOW,
            remediation=f"Increase pedestrian clearance to {required_clearance}s" if not passed else "",
            context=context or {"crossing_distance_m": crossing_distance_m},
        )
        
        self.results.append(result)
        return result
    
    def check_left_turn_phase(
        self,
        left_turn_volume_vph: int,
        opposing_volume_vph: int,
        has_protected_phase: bool,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if protected left turn phase is warranted.
        
        IRC:119 specifies protected left turn phase requirements:
        - Left turn volume > 100 vph, OR
        - Product (left × opposing) > 50,000, OR
        - Crash history indicates need
        
        Args:
            left_turn_volume_vph: Left turn volume in vph
            opposing_volume_vph: Opposing through volume in vph
            has_protected_phase: Whether protected phase exists
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        # Check warrant conditions
        volume_product = left_turn_volume_vph * opposing_volume_vph
        needs_protected = (
            left_turn_volume_vph > 100 or
            volume_product > 50000
        )
        
        passed = not needs_protected or has_protected_phase
        
        if not needs_protected:
            message = "Protected left turn phase not warranted"
        elif has_protected_phase:
            message = f"Protected left turn phase correctly provided (LT={left_turn_volume_vph}, Opp={opposing_volume_vph})"
        else:
            message = f"Protected left turn phase warranted but missing (LT×Opp={volume_product})"
        
        result = CheckResult(
            rule=IRC119Rule.LEFT_TURN_PHASE,
            passed=passed,
            actual_value=f"Protected={has_protected_phase}",
            required_value="Protected required" if needs_protected else "Not required",
            message=message,
            severity=ViolationSeverity.HIGH if not passed else ViolationSeverity.LOW,
            remediation="Add protected left turn phase" if not passed else "",
            context=context or {
                "left_turn_volume_vph": left_turn_volume_vph,
                "opposing_volume_vph": opposing_volume_vph,
                "volume_product": volume_product,
            },
        )
        
        self.results.append(result)
        return result
    
    def check_startup_lost_time(
        self,
        startup_time_sec: float,
        context: dict[str, Any] | None = None,
    ) -> CheckResult:
        """
        Check if startup lost time is within acceptable range.
        
        IRC:119 assumes 2-3 seconds startup lost time for
        signal timing calculations.
        
        Args:
            startup_time_sec: Observed startup lost time in seconds
            context: Additional context information
        
        Returns:
            CheckResult with pass/fail status
        """
        min_startup = 2.0
        max_startup = 3.0
        
        passed = min_startup <= startup_time_sec <= max_startup
        
        if passed:
            message = f"Startup lost time {startup_time_sec}s is within {min_startup}-{max_startup}s range"
        elif startup_time_sec < min_startup:
            message = f"Startup lost time {startup_time_sec}s is below {min_startup}s (aggressive)"
        else:
            message = f"Startup lost time {startup_time_sec}s exceeds {max_startup}s (may indicate driver confusion)"
        
        result = CheckResult(
            rule=IRC119Rule.STARTUP_LOST_TIME,
            passed=passed,
            actual_value=startup_time_sec,
            required_value=f"{min_startup}-{max_startup}s",
            message=message,
            severity=ViolationSeverity.LOW if not passed else ViolationSeverity.LOW,
            remediation="Review signal visibility and driver awareness" if not passed else "",
            context=context or {},
        )
        
        self.results.append(result)
        return result
    
    def run_all_checks(
        self,
        signal_data: dict[str, Any],
    ) -> list[CheckResult]:
        """
        Run all applicable IRC:119 checks on signal timing data.
        
        Args:
            signal_data: Dictionary containing signal timing attributes
        
        Returns:
            List of all check results
        """
        self.clear_results()
        
        # Cycle time check
        if "cycle_time_sec" in signal_data:
            self.check_cycle_time(
                cycle_time_sec=signal_data["cycle_time_sec"],
            )
        
        # Phase green time checks
        phases = signal_data.get("phases", [])
        approach_speed = signal_data.get("approach_speed_kmh", 50)
        
        for i, phase in enumerate(phases):
            phase_name = phase.get("name", f"Phase {i+1}")
            green_time = phase.get("green_time_sec") or phase.get("duration_sec", 0) - 5
            
            self.check_minimum_green(
                green_time_sec=green_time,
                approach_speed_kmh=approach_speed,
                phase_name=phase_name,
            )
            
            self.check_maximum_green(
                green_time_sec=green_time,
                phase_name=phase_name,
            )
        
        # Yellow interval check
        if "yellow_time_sec" in signal_data:
            self.check_yellow_interval(
                yellow_time_sec=signal_data["yellow_time_sec"],
                approach_speed_kmh=approach_speed,
            )
        
        # All-red clearance check
        if "all_red_sec" in signal_data and "intersection_width_m" in signal_data:
            self.check_all_red_clearance(
                all_red_sec=signal_data["all_red_sec"],
                intersection_width_m=signal_data["intersection_width_m"],
            )
        
        # Pedestrian timing checks
        if "pedestrian_walk_sec" in signal_data:
            self.check_pedestrian_walk_time(
                walk_time_sec=signal_data["pedestrian_walk_sec"],
            )
        
        if "pedestrian_clearance_sec" in signal_data and "crossing_distance_m" in signal_data:
            self.check_pedestrian_clearance(
                clearance_time_sec=signal_data["pedestrian_clearance_sec"],
                crossing_distance_m=signal_data["crossing_distance_m"],
            )
        
        # Left turn phase check
        if "left_turn_volume_vph" in signal_data:
            self.check_left_turn_phase(
                left_turn_volume_vph=signal_data["left_turn_volume_vph"],
                opposing_volume_vph=signal_data.get("opposing_volume_vph", 0),
                has_protected_phase=signal_data.get("has_protected_left", False),
            )
        
        return self.get_all_results()
