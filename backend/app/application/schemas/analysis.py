"""
AXIOM Urban V3.0 - Analysis Schemas

Pydantic models for analysis request/response validation.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.road_types import RoadType


class AnalysisRequest(BaseModel):
    """Request schema for starting a new analysis job."""

    lat: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Latitude in decimal degrees",
        examples=[12.9172],
    )
    lon: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Longitude in decimal degrees",
        examples=[77.6412],
    )
    radius_m: int = Field(
        default=2500,
        ge=500,
        le=5000,
        description="Search radius in meters",
        examples=[2500],
    )
    road_type: RoadType = Field(
        default=RoadType.ALL,
        description="Road type filter for analysis (highway, arterial, collector, local, all)",
        examples=["arterial"],
    )
    proposed_improvement_link_id: Optional[int] = Field(
        default=None,
        description="Optional link ID from previous analysis to test for Braess's paradox",
    )

    @field_validator("lat", "lon")
    @classmethod
    def round_coordinates(cls, v: float) -> float:
        """Round coordinates to 6 decimal places (11cm precision)."""
        return round(v, 6)


class AnalysisResponse(BaseModel):
    """Response schema after creating an analysis job."""

    job_id: UUID
    status: str = "pending"
    created_at: datetime
    estimated_duration_sec: int = Field(
        default=155,
        description="Estimated time to complete analysis",
    )


class JobStatusResponse(BaseModel):
    """Response schema for job status queries."""

    job_id: UUID
    status: str = Field(
        ...,
        description="Job status: pending, running, completed, failed",
    )
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    current_stage: Optional[str] = Field(
        default=None,
        description="Current agent stage (e.g., PHYSICS_BASELINE)",
    )
    progress_percent: int = Field(
        default=0,
        ge=0,
        le=100,
        description="Estimated completion percentage",
    )
    duration_sec: Optional[int] = Field(
        default=None,
        description="Total job duration (only when completed)",
    )
    report_url: Optional[str] = Field(
        default=None,
        description="URL to results endpoint (only when completed)",
    )
    error_message: Optional[str] = Field(
        default=None,
        description="Error details (only when failed)",
    )
