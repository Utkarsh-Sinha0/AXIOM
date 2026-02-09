"""
AXIOM Urban V2.0 - Analysis Jobs Model

Represents corridor analysis job requests and their lifecycle.
"""

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional

from geoalchemy2 import Geography
from sqlalchemy import CheckConstraint, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin, UUIDMixin, utcnow

if TYPE_CHECKING:
    from .corridors import Corridor
    from .reports import AgentThought, GeneratedReport


class JobStatus(str, Enum):
    """Status of an analysis job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class AnalysisJob(Base, UUIDMixin, TimestampMixin):
    """
    Analysis job representing a corridor analysis request.
    
    Tracks the lifecycle of an analysis from creation through completion,
    including input parameters, timing, and error handling.
    """

    __tablename__ = "analysis_jobs"

    # Timing
    started_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True,
        default=None,
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        nullable=True,
        default=None,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String(20),
        default=JobStatus.PENDING.value,
        nullable=False,
    )

    # Spatial - center point of analysis
    center_point: Mapped[Any] = mapped_column(
        Geography(geometry_type="POINT", srid=4326),
        nullable=False,
    )

    # Analysis parameters
    radius_m: Mapped[int] = mapped_column(
        # Keep aligned with API/UI bounds and DB constraint.
        default=500,
        nullable=False,
    )
    input_params: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
    )

    # Error tracking
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        default=None,
    )
    retry_count: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )

    # Relationships
    corridor: Mapped[Optional["Corridor"]] = relationship(
        "Corridor",
        back_populates="job",
        uselist=False,
        cascade="all, delete-orphan",
    )
    thoughts: Mapped[list["AgentThought"]] = relationship(
        "AgentThought",
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="AgentThought.step_number",
    )
    report: Mapped[Optional["GeneratedReport"]] = relationship(
        "GeneratedReport",
        back_populates="job",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # Table constraints and indexes
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "radius_m BETWEEN 50 AND 1500",
            name="valid_radius",
        ),
        Index("idx_jobs_status", "status", postgresql_where="status IN ('pending', 'running')"),
        Index("idx_jobs_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AnalysisJob(id={self.id}, status={self.status})>"

    def start(self) -> None:
        """Mark job as started."""
        self.status = JobStatus.RUNNING.value
        self.started_at = utcnow()

    def complete(self) -> None:
        """Mark job as completed."""
        self.status = JobStatus.COMPLETED.value
        self.completed_at = utcnow()

    def fail(self, error_message: str) -> None:
        """Mark job as failed with error message."""
        self.status = JobStatus.FAILED.value
        self.completed_at = utcnow()
        self.error_message = error_message

    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate job duration in seconds."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    @classmethod
    def create(
        cls,
        lat: float,
        lon: float,
        radius_m: int = 500,
        proposed_improvement_link_id: Optional[int] = None,
    ) -> "AnalysisJob":
        """Factory method to create a new analysis job."""
        return cls(
            center_point=f"POINT({lon} {lat})",
            radius_m=radius_m,
            input_params={
                "lat": lat,
                "lon": lon,
                "radius_m": radius_m,
                "proposed_improvement_link_id": proposed_improvement_link_id,
            },
        )
