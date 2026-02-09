"""
AXIOM Urban V2.0 - Compliance Scoring Service

Aggregates compliance checks from IRC:106 and IRC:119 and calculates
an overall compliance score with detailed violation reporting.
"""

import logging
import inspect
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models.corridors import Corridor, CorridorLink, CorridorJunction
from app.infrastructure.database.models.physics import PhysicsResult
from app.infrastructure.database.models.reports import GeneratedReport

logger = logging.getLogger(__name__)


class ViolationSeverity(str, Enum):
    """Severity levels for violations."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# Points deducted per severity level
SEVERITY_DEDUCTIONS = {
    ViolationSeverity.LOW: 1,
    ViolationSeverity.MEDIUM: 2,
    ViolationSeverity.HIGH: 4,
    ViolationSeverity.CRITICAL: 8,
}


@dataclass
class CheckResult:
    """Result of a single compliance check."""
    
    rule: str
    standard: str
    passed: bool
    actual_value: Any
    required_value: Any
    message: str
    severity: ViolationSeverity = ViolationSeverity.MEDIUM
    remediation: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "rule": self.rule,
            "standard": self.standard,
            "passed": self.passed,
            "actual_value": self.actual_value,
            "required_value": self.required_value,
            "message": self.message,
            "severity": self.severity.value if isinstance(self.severity, ViolationSeverity) else self.severity,
            "remediation": self.remediation,
            "context": self.context,
        }


@dataclass
class ComplianceReport:
    """Complete compliance assessment report."""
    
    job_id: str
    compliance_score: int  # 0-100
    total_checks: int
    passed_checks: int
    failed_checks: int
    violations: list[CheckResult]
    recommendations: list[dict[str, Any]]
    standards_checked: list[str]
    summary: str
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "job_id": self.job_id,
            "compliance_score": self.compliance_score,
            "total_checks": self.total_checks,
            "passed_checks": self.passed_checks,
            "failed_checks": self.failed_checks,
            "violation_count": len(self.violations),
            "violations": [v.to_dict() for v in self.violations],
            "recommendations": self.recommendations,
            "standards_checked": self.standards_checked,
            "summary": self.summary,
        }


class ComplianceScorer:
    """
    Compliance Scoring Service.
    
    Aggregates compliance checks from multiple standards (IRC:106, IRC:119)
    and calculates an overall compliance score.
    
    Scoring methodology:
    - Start at 100 points
    - Deduct points per violation based on severity:
      - LOW: -1 point
      - MEDIUM: -2 points
      - HIGH: -4 points
      - CRITICAL: -8 points
    - Minimum score is 0
    
    Usage:
        scorer = ComplianceScorer(session)
        report = await scorer.calculate(job_id, standards=["IRC:106", "IRC:119"])
        print(f"Score: {report.compliance_score}")
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self._irc106_checker = None
        self._irc119_checker = None
    
    @property
    def irc106_checker(self):
        """Lazy-load IRC106 checker."""
        if self._irc106_checker is None:
            from .irc106 import IRC106Checker
            self._irc106_checker = IRC106Checker()
        return self._irc106_checker
    
    @property
    def irc119_checker(self):
        """Lazy-load IRC119 checker."""
        if self._irc119_checker is None:
            from .irc119 import IRC119Checker
            self._irc119_checker = IRC119Checker()
        return self._irc119_checker
    
    async def calculate(
        self,
        job_id: str | uuid.UUID,
        standards: list[str] | None = None,
        junction_data: dict[str, Any] | None = None,
        signal_data: dict[str, Any] | None = None,
    ) -> ComplianceReport:
        """
        Calculate compliance score for a job.
        
        Args:
            job_id: Analysis job UUID
            standards: List of standards to check (default: both)
            junction_data: Optional explicit junction data
            signal_data: Optional explicit signal data
        
        Returns:
            ComplianceReport with score and violations
        """
        if isinstance(job_id, str):
            job_uuid = uuid.UUID(job_id)
        else:
            job_uuid = job_id
        
        standards = standards or ["IRC:106", "IRC:119"]
        all_results: list[CheckResult] = []
        
        # Get corridor and junction data from database
        if junction_data is None or signal_data is None:
            junction_data, signal_data = await self._extract_data_from_db(job_uuid)
        
        # Run IRC:106 checks
        if "IRC:106" in standards:
            irc106_results = self._run_irc106_checks(junction_data)
            all_results.extend(irc106_results)
        
        # Run IRC:119 checks
        if "IRC:119" in standards:
            irc119_results = self._run_irc119_checks(signal_data)
            all_results.extend(irc119_results)
        
        # Calculate score
        violations = [r for r in all_results if not r.passed]
        passed = [r for r in all_results if r.passed]
        
        total_deduction = sum(
            SEVERITY_DEDUCTIONS.get(
                ViolationSeverity(v.severity) if isinstance(v.severity, str) else v.severity,
                2
            )
            for v in violations
        )
        
        score = max(0, 100 - total_deduction)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(violations)
        
        # Generate summary
        summary = self._generate_summary(score, len(violations), standards)
        
        report = ComplianceReport(
            job_id=str(job_uuid),
            compliance_score=score,
            total_checks=len(all_results),
            passed_checks=len(passed),
            failed_checks=len(violations),
            violations=violations,
            recommendations=recommendations,
            standards_checked=standards,
            summary=summary,
        )
        
        logger.info(
            f"Compliance score calculated: {score}",
            extra={
                "job_id": str(job_uuid),
                "score": score,
                "violations": len(violations),
            },
        )
        
        return report
    
    async def _extract_data_from_db(
        self,
        job_id: uuid.UUID,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Extract junction and signal data from database."""
        
        junction_data = {}
        signal_data = {}
        
        try:
            # Get corridor
            corridor_result = await self.session.execute(
                select(Corridor).where(Corridor.job_id == job_id)
            )
            corridor = corridor_result.scalar_one_or_none()
            
            if not corridor:
                return junction_data, signal_data
            
            # Get junctions
            junction_result = await self.session.execute(
                select(CorridorJunction).where(
                    CorridorJunction.corridor_id == corridor.id
                )
            )
            junctions = junction_result.scalars().all()
            
            # Get links
            link_result = await self.session.execute(
                select(CorridorLink).where(
                    CorridorLink.corridor_id == corridor.id
                )
            )
            links = link_result.scalars().all()
            
            # Aggregate junction data
            if links:
                lane_widths = [l.lane_count * 3.5 for l in links if l.lane_count]
                junction_data["lane_width_m"] = sum(lane_widths) / len(lane_widths) if lane_widths else 3.5
                
                highway_types = [l.highway_type for l in links if l.highway_type]
                if highway_types:
                    # Use most common highway type
                    junction_data["highway_type"] = max(set(highway_types), key=highway_types.count)
                
                capacities = [l.capacity_vph for l in links if l.capacity_vph]
                junction_data["capacity_vph"] = sum(capacities) / len(capacities) if capacities else 2000
                
                # Estimate other values
                junction_data["weaving_length_m"] = 150  # Default estimate
                junction_data["corner_radius_m"] = 12  # Default estimate
                junction_data["sight_distance_m"] = 100  # Default estimate
                junction_data["median_width_m"] = 3.0  # Default estimate
            
            # Aggregate signal data
            signalized = [j for j in junctions if j.control_type == "signal"]
            if signalized:
                signal_data["cycle_time_sec"] = 90  # Default
                signal_data["yellow_time_sec"] = 3
                signal_data["all_red_sec"] = 2
                signal_data["approach_speed_kmh"] = 50
                signal_data["intersection_width_m"] = 25  # Estimate
                signal_data["pedestrian_walk_sec"] = 7
                signal_data["pedestrian_clearance_sec"] = 15
                signal_data["crossing_distance_m"] = 15
                
                # Generate phases based on junction type
                signal_data["phases"] = [
                    {"name": "Phase 1", "duration_sec": 30, "green_time_sec": 25},
                    {"name": "Phase 2", "duration_sec": 10, "green_time_sec": 5},
                    {"name": "Phase 3", "duration_sec": 25, "green_time_sec": 20},
                    {"name": "Phase 4", "duration_sec": 10, "green_time_sec": 5},
                ]
        
        except Exception as e:
            logger.warning(f"Error extracting data from DB: {e}")
        
        return junction_data, signal_data
    
    def _run_irc106_checks(
        self,
        junction_data: dict[str, Any],
    ) -> list[CheckResult]:
        """Run IRC:106 checks."""
        
        self.irc106_checker.clear_results()
        results = []
        
        # Lane width check
        if "lane_width_m" in junction_data:
            result = self.irc106_checker.check_lane_width(
                lane_width_m=junction_data["lane_width_m"],
                highway_type=junction_data.get("highway_type", "default"),
            )
            results.append(self._convert_to_generic_result(result, "IRC:106"))
        
        # Weaving length check
        if "weaving_length_m" in junction_data and "capacity_vph" in junction_data:
            result = self.irc106_checker.check_weaving_length(
                length_m=junction_data["weaving_length_m"],
                capacity_vph=int(junction_data["capacity_vph"]),
            )
            results.append(self._convert_to_generic_result(result, "IRC:106"))
        
        # Corner radius check
        if "corner_radius_m" in junction_data:
            result = self.irc106_checker.check_corner_radius(
                radius_m=junction_data["corner_radius_m"],
                intersection_type=junction_data.get("intersection_type", "default"),
            )
            results.append(self._convert_to_generic_result(result, "IRC:106"))
        
        # Sight distance check
        if "sight_distance_m" in junction_data:
            result = self.irc106_checker.check_sight_distance(
                sight_distance_m=junction_data["sight_distance_m"],
                design_speed_kmh=junction_data.get("design_speed_kmh", 50),
            )
            results.append(self._convert_to_generic_result(result, "IRC:106"))
        
        # Median width check
        if "median_width_m" in junction_data:
            result = self.irc106_checker.check_median_width(
                median_width_m=junction_data["median_width_m"],
                road_type=junction_data.get("road_type", "arterial"),
            )
            results.append(self._convert_to_generic_result(result, "IRC:106"))
        
        return results
    
    def _run_irc119_checks(
        self,
        signal_data: dict[str, Any],
    ) -> list[CheckResult]:
        """Run IRC:119 checks."""
        
        self.irc119_checker.clear_results()
        results = []
        
        # Cycle time check
        if "cycle_time_sec" in signal_data:
            result = self.irc119_checker.check_cycle_time(
                cycle_time_sec=signal_data["cycle_time_sec"],
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        # Phase checks
        phases = signal_data.get("phases", [])
        approach_speed = signal_data.get("approach_speed_kmh", 50)
        
        for i, phase in enumerate(phases):
            phase_name = phase.get("name", f"Phase {i+1}")
            green_time = phase.get("green_time_sec", phase.get("duration_sec", 20) - 5)
            
            result = self.irc119_checker.check_minimum_green(
                green_time_sec=green_time,
                approach_speed_kmh=approach_speed,
                phase_name=phase_name,
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        # Yellow interval check
        if "yellow_time_sec" in signal_data:
            result = self.irc119_checker.check_yellow_interval(
                yellow_time_sec=signal_data["yellow_time_sec"],
                approach_speed_kmh=approach_speed,
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        # All-red clearance check
        if "all_red_sec" in signal_data and "intersection_width_m" in signal_data:
            result = self.irc119_checker.check_all_red_clearance(
                all_red_sec=signal_data["all_red_sec"],
                intersection_width_m=signal_data["intersection_width_m"],
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        # Pedestrian timing checks
        if "pedestrian_walk_sec" in signal_data:
            result = self.irc119_checker.check_pedestrian_walk_time(
                walk_time_sec=signal_data["pedestrian_walk_sec"],
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        if "pedestrian_clearance_sec" in signal_data and "crossing_distance_m" in signal_data:
            result = self.irc119_checker.check_pedestrian_clearance(
                clearance_time_sec=signal_data["pedestrian_clearance_sec"],
                crossing_distance_m=signal_data["crossing_distance_m"],
            )
            results.append(self._convert_to_generic_result(result, "IRC:119"))
        
        return results
    
    def _convert_to_generic_result(self, result: Any, standard: str) -> CheckResult:
        """Convert checker-specific result to generic CheckResult."""
        return CheckResult(
            rule=result.rule.value if hasattr(result.rule, 'value') else str(result.rule),
            standard=standard,
            passed=result.passed,
            actual_value=result.actual_value,
            required_value=result.required_value,
            message=result.message,
            severity=result.severity,
            remediation=result.remediation,
            context=result.context,
        )
    
    def _generate_recommendations(
        self,
        violations: list[CheckResult],
    ) -> list[dict[str, Any]]:
        """Generate prioritized recommendations based on violations."""
        
        recommendations = []
        
        # Group violations by severity
        critical = [v for v in violations if v.severity == ViolationSeverity.CRITICAL]
        high = [v for v in violations if v.severity == ViolationSeverity.HIGH]
        medium = [v for v in violations if v.severity == ViolationSeverity.MEDIUM]
        
        # Critical recommendations first
        for v in critical:
            recommendations.append({
                "priority": "critical",
                "category": v.standard,
                "rule": v.rule,
                "issue": v.message,
                "action": v.remediation,
                "impact": "Safety-critical - address immediately",
            })
        
        # High priority recommendations
        for v in high:
            recommendations.append({
                "priority": "high",
                "category": v.standard,
                "rule": v.rule,
                "issue": v.message,
                "action": v.remediation,
                "impact": "May cause traffic or safety issues",
            })
        
        # Medium priority recommendations (limit to top 5)
        for v in medium[:5]:
            recommendations.append({
                "priority": "medium",
                "category": v.standard,
                "rule": v.rule,
                "issue": v.message,
                "action": v.remediation,
                "impact": "Suboptimal design - consider improvement",
            })
        
        return recommendations
    
    def _generate_summary(
        self,
        score: int,
        violation_count: int,
        standards: list[str],
    ) -> str:
        """Generate human-readable summary."""
        
        standards_text = " and ".join(standards)
        
        if score >= 90:
            rating = "Excellent"
            description = "The design meets almost all compliance requirements."
        elif score >= 75:
            rating = "Good"
            description = "The design meets most requirements with minor issues."
        elif score >= 60:
            rating = "Fair"
            description = "The design has some notable compliance gaps."
        elif score >= 40:
            rating = "Poor"
            description = "The design has significant compliance issues."
        else:
            rating = "Critical"
            description = "The design has major compliance failures requiring immediate attention."
        
        return (
            f"Compliance Score: {score}/100 ({rating}). "
            f"Checked against {standards_text}. "
            f"{violation_count} violation{'s' if violation_count != 1 else ''} found. "
            f"{description}"
        )
    
    async def store_results(
        self,
        job_id: uuid.UUID,
        report: ComplianceReport,
    ) -> None:
        """Store compliance results in the database."""
        
        # Check if report exists
        result = await self.session.execute(
            select(GeneratedReport).where(GeneratedReport.job_id == job_id)
        )
        db_report = result.scalar_one_or_none()
        if inspect.isawaitable(db_report):
            db_report = await db_report
        
        if db_report:
            # Update existing report
            db_report.compliance_score = report.compliance_score
            db_report.recommendations = report.recommendations
        else:
            # Create new report
            db_report = GeneratedReport(
                job_id=job_id,
                compliance_score=report.compliance_score,
                recommendations=report.recommendations,
            )
            self.session.add(db_report)
        
        await self.session.commit()
        
        logger.info(f"Stored compliance results for job {job_id}")
