"""
AXIOM Urban V2.0 - Physics Results Model

Stores LWR shockwave and Braess's paradox calculation results.
"""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .corridors import CorridorLink
    from .jobs import AnalysisJob


class PhysicsResult(Base):
    """
    Physics calculation results for a corridor link.
    
    Stores both LWR shockwave analysis and Braess's paradox detection results.
    Each job+link combination has exactly one result row.
    """

    __tablename__ = "physics_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # References
    job_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    link_id: Mapped[int] = mapped_column(
        ForeignKey("corridor_links.id", ondelete="CASCADE"),
        nullable=False,
    )

    # LWR Model Results
    density_crit: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )  # Critical density (veh/km)

    wave_speed: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )  # Shockwave speed (km/hr, negative = upstream)

    queue_length_m: Mapped[Optional[float]] = mapped_column(
        Numeric(8, 2),
        nullable=True,
    )  # Estimated queue length in meters

    cascade_time_min: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )  # Time to cascade to upstream junction

    # Braess's Paradox Results
    paradox_risk: Mapped[Optional[float]] = mapped_column(
        Numeric(4, 2),
        nullable=True,
    )  # 0-1 scale

    system_cost_delta_pct: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 2),
        nullable=True,
    )  # % change in total travel time

    # Metadata
    calculated_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )
    model_version: Mapped[str] = mapped_column(
        String(20),
        default="LWR-v1.0",
        nullable=False,
    )

    # Relationships
    job: Mapped["AnalysisJob"] = relationship(
        "AnalysisJob",
    )
    link: Mapped["CorridorLink"] = relationship(
        "CorridorLink",
        back_populates="physics_results",
    )

    __table_args__ = (
        UniqueConstraint("job_id", "link_id", name="unique_job_link"),
        CheckConstraint(
            "paradox_risk IS NULL OR (paradox_risk >= 0 AND paradox_risk <= 1)",
            name="valid_paradox_risk",
        ),
        Index("idx_physics_job", "job_id"),
        Index("idx_physics_link", "link_id"),
        Index(
            "idx_physics_critical",
            "wave_speed",
            postgresql_where="wave_speed < -15",
        ),
    )

    def __repr__(self) -> str:
        return f"<PhysicsResult(job={self.job_id}, link={self.link_id}, wave_speed={self.wave_speed})>"

    @property
    def is_critical(self) -> bool:
        """Check if this link has critical congestion."""
        return self.wave_speed is not None and self.wave_speed < -15

    @property
    def has_braess_risk(self) -> bool:
        """Check if Braess's paradox is a significant risk."""
        return self.paradox_risk is not None and self.paradox_risk > 0.7
