"""
AXIOM Urban V2.0 - Results Schemas

Pydantic models for analysis results.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class CriticalLink(BaseModel):
    """A road link identified as critical by LWR analysis."""

    link_id: int
    highway_type: str = Field(
        ...,
        description="Road type: primary, secondary, tertiary",
    )
    shockwave_speed: float = Field(
        ...,
        description="Shockwave speed in km/hr (negative = upstream)",
    )
    cascade_time_min: float = Field(
        ...,
        description="Time for queue to reach upstream junction",
    )
    geojson: Dict[str, Any] = Field(
        ...,
        description="GeoJSON LineString geometry",
    )


class BraessAnalysis(BaseModel):
    """Results of Braess's paradox detection."""

    improvement_link_id: int
    paradox_risk: float = Field(
        ...,
        ge=0,
        le=1,
        description="Paradox risk score (0-1)",
    )
    system_cost_delta_pct: float = Field(
        ...,
        description="Percentage change in total system travel time",
    )
    recommendation: str = Field(
        ...,
        description="ABORT, CAUTION, or PROCEED",
    )


class Recommendation(BaseModel):
    """A design or improvement recommendation."""

    type: str = Field(
        ...,
        description="Type: signal_optimization, capacity_increase, geometric_redesign",
    )
    junction_id: Optional[int] = None
    link_id: Optional[int] = None
    severity: str = Field(
        default="medium",
        description="Severity: high, medium, low",
    )
    description: str
    irc_clause: Optional[str] = Field(
        default=None,
        description="Relevant IRC:106 or IRC:119 clause",
    )


class AnalysisResultsResponse(BaseModel):
    """Complete analysis results for a finished job."""

    job_id: UUID
    summary: str = Field(
        ...,
        description="Executive summary (200-300 words)",
    )
    compliance_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="IRC compliance score",
    )
    critical_links: List[CriticalLink] = Field(
        default=[],
        description="Links with severe congestion (shockwave < -15 km/hr)",
    )
    braess_analysis: Optional[BraessAnalysis] = Field(
        default=None,
        description="Braess paradox results (if improvement link was tested)",
    )
    recommendations: List[Recommendation] = Field(
        default=[],
        description="Design and improvement recommendations",
    )
    geometry_svgs: Dict[str, str] = Field(
        default={},
        description="SVG geometry files keyed by junction ID",
    )
    pdf_url: str = Field(
        ...,
        description="URL to download PDF report",
    )
    report_data: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structured report data (before/after, risks, validation, costs)",
    )
    created_at: datetime
