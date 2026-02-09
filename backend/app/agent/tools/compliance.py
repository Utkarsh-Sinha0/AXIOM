"""
AXIOM Urban V2.0 - IRC Compliance Agent Tool

Agent tool for verifying proposed designs against Indian Roads Congress standards.
Runs compliance checks and returns scores with detailed violation reports.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.compliance.scoring import ComplianceScorer, ComplianceReport

logger = logging.getLogger(__name__)


@dataclass
class ComplianceResult:
    """Result of the compliance verification operation."""
    
    success: bool
    job_id: str
    compliance_score: int
    violation_count: int
    standards_checked: list[str]
    violations: list[dict[str, Any]] = field(default_factory=list)
    recommendations: list[dict[str, Any]] = field(default_factory=list)
    summary: str = ""
    execution_time_ms: int = 0
    error: str | None = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for agent response."""
        return {
            "success": self.success,
            "job_id": self.job_id,
            "compliance_score": self.compliance_score,
            "violation_count": self.violation_count,
            "standards_checked": self.standards_checked,
            "violations": self.violations[:10],  # Limit for response size
            "recommendations": self.recommendations[:5],  # Top 5 recommendations
            "summary": self.summary,
            "execution_time_ms": self.execution_time_ms,
            "error": self.error,
        }


class VerifyComplianceTool:
    """
    Agent tool for verifying IRC compliance.
    
    This tool:
    1. Retrieves corridor and junction data from the database
    2. Runs applicable IRC:106 and IRC:119 compliance checks
    3. Calculates an overall compliance score (0-100)
    4. Generates prioritized recommendations for violations
    5. Stores results in the generated_reports table
    
    Supported standards:
    - IRC:106: At-Grade Intersections (geometry, dimensions)
    - IRC:119: Traffic Signal Design (timing, phases)
    
    Scoring methodology:
    - Start at 100 points
    - Deduct based on violation severity:
      - LOW: -1 point
      - MEDIUM: -2 points
      - HIGH: -4 points
      - CRITICAL: -8 points
    
    Usage by agent:
        result = await tool.execute(
            job_id="uuid",
            standards=["IRC:106", "IRC:119"]  # Optional, defaults to both
        )
    """
    
    # Tool metadata for Gemini function calling
    TOOL_NAME = "verify_irc_compliance"
    TOOL_DESCRIPTION = (
        "Verifies the proposed design against Indian Roads Congress standards. "
        "Checks IRC:106 (At-Grade Intersections) and IRC:119 (Signal Design). "
        "Returns a compliance score (0-100) with detailed violation reports."
    )
    
    # Valid standards
    VALID_STANDARDS = ["IRC:106", "IRC:119"]
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.scorer = ComplianceScorer(session)
    
    async def execute(
        self,
        job_id: str,
        standards: list[str] | None = None,
        junction_data: dict[str, Any] | None = None,
        signal_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Execute the compliance verification operation.
        
        Args:
            job_id: Analysis job UUID string
            standards: List of IRC standards to check (optional)
            junction_data: Optional explicit junction data for testing
            signal_data: Optional explicit signal data for testing
        
        Returns:
            Dictionary with compliance results
        """
        start_time = time.monotonic()
        
        # Validate job_id
        try:
            job_uuid = uuid.UUID(job_id)
        except ValueError:
            return ComplianceResult(
                success=False,
                job_id=job_id,
                compliance_score=0,
                violation_count=0,
                standards_checked=[],
                error=f"Invalid job_id: {job_id}",
            ).to_dict()
        
        # Validate and normalize standards
        if standards is None:
            standards = self.VALID_STANDARDS.copy()
        else:
            # Normalize format (e.g., "IRC106" -> "IRC:106")
            normalized = []
            for s in standards:
                s_upper = s.upper()
                if s_upper in ["IRC106", "IRC:106"]:
                    normalized.append("IRC:106")
                elif s_upper in ["IRC119", "IRC:119"]:
                    normalized.append("IRC:119")
                else:
                    return ComplianceResult(
                        success=False,
                        job_id=job_id,
                        compliance_score=0,
                        violation_count=0,
                        standards_checked=[],
                        error=f"Invalid standard: {s}. Must be one of: {self.VALID_STANDARDS}",
                    ).to_dict()
            standards = normalized
        
        logger.info(
            "Starting compliance verification",
            extra={
                "job_id": job_id,
                "standards": standards,
            },
        )
        
        try:
            # Run compliance checks
            report = await self.scorer.calculate(
                job_id=job_uuid,
                standards=standards,
                junction_data=junction_data,
                signal_data=signal_data,
            )
            
            # Store results in database (non-fatal if persistence fails)
            try:
                await self.scorer.store_results(job_uuid, report)
            except Exception as exc:
                logger.warning(f"Compliance result persistence failed: {exc}")
            
            execution_time_ms = int((time.monotonic() - start_time) * 1000)
            
            result = ComplianceResult(
                success=True,
                job_id=job_id,
                compliance_score=report.compliance_score,
                violation_count=len(report.violations),
                standards_checked=report.standards_checked,
                violations=[v.to_dict() for v in report.violations],
                recommendations=report.recommendations,
                summary=report.summary,
                execution_time_ms=execution_time_ms,
            )
            
            logger.info(
                "Compliance verification completed",
                extra={
                    "job_id": job_id,
                    "score": report.compliance_score,
                    "violations": len(report.violations),
                    "execution_time_ms": execution_time_ms,
                },
            )
            
            return result.to_dict()
        
        except Exception as e:
            execution_time_ms = int((time.monotonic() - start_time) * 1000)
            logger.exception(f"Unexpected error in compliance verification: {e}")
            
            return ComplianceResult(
                success=False,
                job_id=job_id,
                compliance_score=0,
                violation_count=0,
                standards_checked=standards,
                execution_time_ms=execution_time_ms,
                error=f"Unexpected error: {str(e)}",
            ).to_dict()
    
    async def execute_with_explicit_data(
        self,
        job_id: str,
        junction_data: dict[str, Any],
        signal_data: dict[str, Any] | None = None,
        standards: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Execute compliance checks with explicitly provided data.
        
        Useful for testing or when data is already available
        without database lookup.
        
        Args:
            job_id: Analysis job UUID string
            junction_data: Junction geometry data for IRC:106
            signal_data: Signal timing data for IRC:119
            standards: List of IRC standards to check
        
        Returns:
            Dictionary with compliance results
        """
        return await self.execute(
            job_id=job_id,
            standards=standards,
            junction_data=junction_data,
            signal_data=signal_data,
        )
    
    @staticmethod
    def get_example_junction_data() -> dict[str, Any]:
        """
        Get example junction data structure for testing.
        
        Returns:
            Dictionary with all possible junction data fields
        """
        return {
            "lane_width_m": 3.5,
            "highway_type": "primary",
            "weaving_length_m": 150,
            "capacity_vph": 3000,
            "corner_radius_m": 12,
            "intersection_type": "arterial-collector",
            "has_truck_turning": True,
            "sight_distance_m": 100,
            "design_speed_kmh": 50,
            "median_width_m": 3.5,
            "road_type": "arterial",
            "allows_u_turn": False,
            "island_area_sqm": 5.0,
            "island_type": "divisional",
            "turning_lane_length_m": 100,
            "approach_speed_kmh": 50,
            "is_left_turn": True,
            "approach_gradient_pct": 2.5,
        }
    
    @staticmethod
    def get_example_signal_data() -> dict[str, Any]:
        """
        Get example signal data structure for testing.
        
        Returns:
            Dictionary with all possible signal data fields
        """
        return {
            "cycle_time_sec": 90,
            "approach_speed_kmh": 50,
            "yellow_time_sec": 3,
            "all_red_sec": 2,
            "intersection_width_m": 25,
            "pedestrian_walk_sec": 7,
            "pedestrian_clearance_sec": 15,
            "crossing_distance_m": 18,
            "left_turn_volume_vph": 150,
            "opposing_volume_vph": 800,
            "has_protected_left": True,
            "phases": [
                {"name": "Phase 1", "duration_sec": 30, "green_time_sec": 25},
                {"name": "Phase 2", "duration_sec": 15, "green_time_sec": 10},
                {"name": "Phase 3", "duration_sec": 25, "green_time_sec": 20},
                {"name": "Phase 4", "duration_sec": 15, "green_time_sec": 10},
            ],
        }


# Tool schema for export
COMPLIANCE_TOOL_SCHEMA = {
    "name": VerifyComplianceTool.TOOL_NAME,
    "description": VerifyComplianceTool.TOOL_DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "job_id": {
                "type": "string",
                "description": "UUID of the analysis job",
            },
            "standards": {
                "type": "array",
                "description": "List of IRC standards to check (default: both)",
                "items": {
                    "type": "string",
                    "enum": ["IRC:106", "IRC:119"],
                },
            },
        },
        "required": ["job_id"],
    },
}
